"use client";

import * as React from "react";
import * as PopoverPrimitive from "@radix-ui/react-popover";
import {
  addMonths,
  eachDayOfInterval,
  endOfMonth,
  endOfWeek,
  format,
  isAfter,
  isBefore,
  isSameDay,
  isSameMonth,
  isToday,
  isValid,
  parse,
  startOfDay,
  startOfMonth,
  startOfWeek,
  subDays,
  subMonths,
} from "date-fns";
import {
  Calendar as CalendarIcon,
  CalendarClock,
  CalendarRange,
  ChevronLeft,
  ChevronRight,
  Clock,
  X,
} from "lucide-react";
import { cn } from "@/lib/utils/cn";
import { Button } from "@/components/ui/button";
import { Select } from "@/components/ui/select";

const WEEKDAYS = ["Su", "Mo", "Tu", "We", "Th", "Fr", "Sa"];
const MONTHS = [
  "January",
  "February",
  "March",
  "April",
  "May",
  "June",
  "July",
  "August",
  "September",
  "October",
  "November",
  "December",
];

function parseIsoDate(value?: string): Date | null {
  if (!value) return null;
  const parsed = parse(value.slice(0, 10), "yyyy-MM-dd", new Date());
  return isValid(parsed) ? parsed : null;
}

function formatIsoDate(date: Date): string {
  return format(date, "yyyy-MM-dd");
}

function parseTime24(value?: string): { hour24: number; minute: number } | null {
  if (!value) return null;
  const match = value.trim().match(/^(\d{1,2}):(\d{2})/);
  if (!match) return null;
  const h = Number(match[1]);
  const m = Number(match[2]);
  if (Number.isNaN(h) || Number.isNaN(m) || h < 0 || h > 23 || m < 0 || m > 59) {
    return null;
  }
  return { hour24: h, minute: m };
}

function formatTime24(hour24: number, minute: number): string {
  return `${String(hour24).padStart(2, "0")}:${String(minute).padStart(2, "0")}`;
}

function formatTimeDisplay(value: string, use12Hour: boolean): string {
  const parsed = parseTime24(value);
  if (!parsed) return "";
  if (!use12Hour) return formatTime24(parsed.hour24, parsed.minute);
  const period = parsed.hour24 >= 12 ? "PM" : "AM";
  const h12 = parsed.hour24 % 12 === 0 ? 12 : parsed.hour24 % 12;
  return `${String(h12).padStart(2, "0")}:${String(parsed.minute).padStart(2, "0")} ${period}`;
}

// ---------------------------------------------------------------------------
// Internal Calendar Grid
// ---------------------------------------------------------------------------

interface CalendarGridProps {
  month: Date;
  onMonthChange: (next: Date) => void;
  selected?: Date | null;
  rangeStart?: Date | null;
  rangeEnd?: Date | null;
  minDate?: Date | null;
  maxDate?: Date | null;
  onSelectDay: (day: Date) => void;
}

function CalendarGrid({
  month,
  onMonthChange,
  selected,
  rangeStart,
  rangeEnd,
  minDate,
  maxDate,
  onSelectDay,
}: CalendarGridProps) {
  const start = startOfWeek(startOfMonth(month), { weekStartsOn: 0 });
  const end = endOfWeek(endOfMonth(month), { weekStartsOn: 0 });
  const days = eachDayOfInterval({ start, end });

  const currentYear = month.getFullYear();
  const years = React.useMemo(() => {
    const base = new Date().getFullYear();
    const list: number[] = [];
    for (let y = base - 80; y <= base + 15; y++) list.push(y);
    return list;
  }, []);

  const isDisabled = (day: Date) => {
    const d = startOfDay(day);
    if (minDate && isBefore(d, startOfDay(minDate))) return true;
    if (maxDate && isAfter(d, startOfDay(maxDate))) return true;
    return false;
  };

  return (
    <div className="w-[272px] select-none p-3">
      {/* Header: Prev / Month + Year dropdowns / Next */}
      <div className="mb-3 flex items-center justify-between gap-1.5">
        <Button
          type="button"
          size="icon"
          variant="ghost"
          className="h-7 w-7 shrink-0"
          onClick={() => onMonthChange(subMonths(month, 1))}
          aria-label="Previous month"
        >
          <ChevronLeft className="h-4 w-4" />
        </Button>

        <div className="flex flex-1 items-center gap-1">
          <Select
            size="sm"
            searchable={false}
            aria-label="Month"
            value={String(month.getMonth())}
            onValueChange={(val) =>
              onMonthChange(new Date(currentYear, Number(val), 1))
            }
            options={MONTHS.map((m, idx) => ({ value: String(idx), label: m.slice(0, 3) }))}
            className="flex-1"
          />
          <Select
            size="sm"
            searchable={false}
            aria-label="Year"
            value={String(currentYear)}
            onValueChange={(val) =>
              onMonthChange(new Date(Number(val), month.getMonth(), 1))
            }
            options={years.map((y) => ({ value: String(y), label: String(y) }))}
            className="w-[78px]"
          />
        </div>

        <Button
          type="button"
          size="icon"
          variant="ghost"
          className="h-7 w-7 shrink-0"
          onClick={() => onMonthChange(addMonths(month, 1))}
          aria-label="Next month"
        >
          <ChevronRight className="h-4 w-4" />
        </Button>
      </div>

      {/* Weekday labels */}
      <div className="mb-1 grid grid-cols-7 text-center">
        {WEEKDAYS.map((wd) => (
          <span
            key={wd}
            className="py-1 text-[11px] font-medium text-muted-foreground"
          >
            {wd}
          </span>
        ))}
      </div>

      {/* Days */}
      <div className="grid grid-cols-7 gap-y-0.5">
        {days.map((day) => {
          const inMonth = isSameMonth(day, month);
          const disabled = isDisabled(day);
          const isSel = selected ? isSameDay(day, selected) : false;
          const isStart = rangeStart ? isSameDay(day, rangeStart) : false;
          const isEnd = rangeEnd ? isSameDay(day, rangeEnd) : false;
          const inRange =
            rangeStart &&
            rangeEnd &&
            isAfter(startOfDay(day), startOfDay(rangeStart)) &&
            isBefore(startOfDay(day), startOfDay(rangeEnd));
          const today = isToday(day);

          return (
            <button
              key={day.toISOString()}
              type="button"
              disabled={disabled}
              onClick={() => onSelectDay(day)}
              aria-label={format(day, "PPP")}
              aria-pressed={isSel || isStart || isEnd}
              className={cn(
                "mx-auto flex h-8 w-8 items-center justify-center rounded-md text-xs font-medium tabular-nums transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
                !inMonth && "text-muted-foreground/45",
                disabled && "cursor-not-allowed opacity-35",
                inRange && "rounded-none bg-primary-soft text-primary",
                isSel || isStart || isEnd
                  ? "bg-primary font-semibold text-primary-foreground shadow-xs"
                  : today
                    ? "border border-primary/50 text-primary hover:bg-primary-soft/60"
                    : "hover:bg-muted"
              )}
            >
              {day.getDate()}
            </button>
          );
        })}
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Internal Time Wheel Columns
// ---------------------------------------------------------------------------

interface TimeColumnsProps {
  value: string;
  onChange: (next24: string) => void;
  minuteStep?: number;
  use12Hour?: boolean;
}

function TimeColumns({
  value,
  onChange,
  minuteStep = 5,
  use12Hour = true,
}: TimeColumnsProps) {
  const parsed = parseTime24(value) ?? { hour24: 9, minute: 0 };
  const isPm = parsed.hour24 >= 12;
  const hour12 = parsed.hour24 % 12 === 0 ? 12 : parsed.hour24 % 12;

  const hours = use12Hour
    ? [12, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11]
    : Array.from({ length: 24 }, (_, i) => i);

  const minutes = React.useMemo(() => {
    const step = Math.max(1, Math.min(30, minuteStep));
    const list: number[] = [];
    for (let m = 0; m < 60; m += step) list.push(m);
    if (!list.includes(parsed.minute)) {
      list.push(parsed.minute);
      list.sort((a, b) => a - b);
    }
    return list;
  }, [minuteStep, parsed.minute]);

  const setHour = (h: number) => {
    const next24 = use12Hour
      ? isPm
        ? h === 12
          ? 12
          : h + 12
        : h === 12
          ? 0
          : h
      : h;
    onChange(formatTime24(next24, parsed.minute));
  };

  const setMinute = (m: number) => {
    onChange(formatTime24(parsed.hour24, m));
  };

  const setPeriod = (pm: boolean) => {
    let h24 = parsed.hour24;
    if (pm && h24 < 12) h24 += 12;
    if (!pm && h24 >= 12) h24 -= 12;
    onChange(formatTime24(h24, parsed.minute));
  };

  return (
    <div className="flex flex-col gap-2.5 p-3">
      <div className="flex items-center justify-between gap-2">
        <span className="text-[11px] font-semibold uppercase tracking-wider text-muted-foreground">
          Time
        </span>
        {use12Hour ? (
          <div className="inline-flex rounded-md border border-border bg-muted/40 p-0.5">
            {(["AM", "PM"] as const).map((period) => {
              const active = (period === "PM") === isPm;
              return (
                <button
                  key={period}
                  type="button"
                  onClick={() => setPeriod(period === "PM")}
                  className={cn(
                    "rounded px-2 py-0.5 text-[11px] font-semibold transition-colors",
                    active
                      ? "bg-primary text-primary-foreground shadow-2xs"
                      : "text-muted-foreground hover:text-foreground"
                  )}
                >
                  {period}
                </button>
              );
            })}
          </div>
        ) : null}
      </div>

      <div className="grid grid-cols-2 gap-2">
        {/* Hours */}
        <div className="space-y-1">
          <p className="text-center text-[10px] font-medium uppercase text-muted-foreground">
            Hr
          </p>
          <div className="h-44 overflow-y-auto rounded-md border border-border bg-muted/20 p-1 space-y-0.5">
            {hours.map((h) => {
              const active = use12Hour ? h === hour12 : h === parsed.hour24;
              return (
                <button
                  key={h}
                  type="button"
                  onClick={() => setHour(h)}
                  className={cn(
                    "block w-full rounded px-2 py-1 text-center font-mono text-xs tabular-nums transition-colors",
                    active
                      ? "bg-primary font-semibold text-primary-foreground"
                      : "text-foreground hover:bg-muted"
                  )}
                >
                  {String(h).padStart(2, "0")}
                </button>
              );
            })}
          </div>
        </div>

        {/* Minutes */}
        <div className="space-y-1">
          <p className="text-center text-[10px] font-medium uppercase text-muted-foreground">
            Min
          </p>
          <div className="h-44 overflow-y-auto rounded-md border border-border bg-muted/20 p-1 space-y-0.5">
            {minutes.map((m) => {
              const active = m === parsed.minute;
              return (
                <button
                  key={m}
                  type="button"
                  onClick={() => setMinute(m)}
                  className={cn(
                    "block w-full rounded px-2 py-1 text-center font-mono text-xs tabular-nums transition-colors",
                    active
                      ? "bg-primary font-semibold text-primary-foreground"
                      : "text-foreground hover:bg-muted"
                  )}
                >
                  {String(m).padStart(2, "0")}
                </button>
              );
            })}
          </div>
        </div>
      </div>

      {/* Quick Presets */}
      <div className="flex flex-wrap gap-1 pt-0.5">
        {["09:00", "12:00", "15:00", "18:00"].map((preset) => (
          <button
            key={preset}
            type="button"
            onClick={() => onChange(preset)}
            className="rounded border border-border bg-card px-1.5 py-0.5 font-mono text-[10px] text-muted-foreground hover:border-primary hover:text-foreground"
          >
            {formatTimeDisplay(preset, use12Hour)}
          </button>
        ))}
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// 1. DatePicker (YYYY-MM-DD)
// ---------------------------------------------------------------------------

export interface DatePickerProps {
  id?: string;
  name?: string;
  value?: string;
  onChange?: (value: string) => void;
  minDate?: string;
  maxDate?: string;
  placeholder?: string;
  clearable?: boolean;
  disabled?: boolean;
  required?: boolean;
  className?: string;
  "aria-label"?: string;
}

export function DatePicker({
  id,
  name,
  value = "",
  onChange,
  minDate,
  maxDate,
  placeholder = "Pick a date",
  clearable = true,
  disabled = false,
  required = false,
  className,
  "aria-label": ariaLabel,
}: DatePickerProps) {
  const selected = parseIsoDate(value);
  const [open, setOpen] = React.useState(false);
  const [viewMonth, setViewMonth] = React.useState<Date>(() => selected ?? new Date());

  React.useEffect(() => {
    if (open && selected) {
      setViewMonth(selected);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open]);

  const handleSelect = (day: Date) => {
    onChange?.(formatIsoDate(day));
    setOpen(false);
  };

  return (
    <div className={cn("relative w-full", className)}>
      {name || required ? (
        <input
          type="text"
          tabIndex={-1}
          aria-hidden="true"
          name={name}
          required={required}
          value={value}
          onChange={() => {}}
          className="pointer-events-none absolute inset-0 h-full w-full opacity-0"
        />
      ) : null}

      <PopoverPrimitive.Root open={open} onOpenChange={(next) => !disabled && setOpen(next)}>
        <PopoverPrimitive.Trigger asChild>
          <button
            id={id}
            type="button"
            disabled={disabled}
            aria-label={ariaLabel}
            className={cn(
              "flex h-9 w-full items-center justify-between gap-2 rounded-md border border-input bg-card px-3 text-left text-sm shadow-2xs transition-colors hover:border-border-strong focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:cursor-not-allowed disabled:opacity-50",
              open && "border-primary ring-2 ring-ring/30"
            )}
          >
            <span className="flex min-w-0 items-center gap-2">
              <CalendarIcon className="h-4 w-4 shrink-0 text-muted-foreground" />
              <span
                className={cn(
                  "truncate tabular-nums",
                  !selected && "text-muted-foreground"
                )}
              >
                {selected ? format(selected, "MMM dd, yyyy") : placeholder}
              </span>
            </span>
            {clearable && value && !disabled ? (
              <span
                role="button"
                tabIndex={-1}
                aria-label="Clear date"
                onClick={(e) => {
                  e.stopPropagation();
                  onChange?.("");
                }}
                className="rounded p-0.5 text-muted-foreground hover:bg-muted hover:text-foreground"
              >
                <X className="h-3.5 w-3.5" />
              </span>
            ) : null}
          </button>
        </PopoverPrimitive.Trigger>

        <PopoverPrimitive.Portal>
          <PopoverPrimitive.Content
            align="start"
            sideOffset={5}
            className="z-[70] rounded-lg border border-border bg-popover text-popover-foreground shadow-md outline-none"
          >
            <CalendarGrid
              month={viewMonth}
              onMonthChange={setViewMonth}
              selected={selected}
              minDate={parseIsoDate(minDate)}
              maxDate={parseIsoDate(maxDate)}
              onSelectDay={handleSelect}
            />
            <div className="flex items-center justify-between border-t border-border bg-muted/25 px-3 py-2">
              <Button
                type="button"
                size="sm"
                variant="ghost"
                className="h-7 px-2 text-xs"
                onClick={() => handleSelect(new Date())}
              >
                Today
              </Button>
              {clearable ? (
                <Button
                  type="button"
                  size="sm"
                  variant="ghost"
                  className="h-7 px-2 text-xs text-muted-foreground"
                  onClick={() => {
                    onChange?.("");
                    setOpen(false);
                  }}
                >
                  Clear
                </Button>
              ) : null}
            </div>
          </PopoverPrimitive.Content>
        </PopoverPrimitive.Portal>
      </PopoverPrimitive.Root>
    </div>
  );
}

// ---------------------------------------------------------------------------
// 2. TimePicker (HH:mm 24h stored, 12h/24h displayed)
// ---------------------------------------------------------------------------

export interface TimePickerProps {
  id?: string;
  name?: string;
  value?: string;
  onChange?: (value: string) => void;
  minuteStep?: number;
  use12Hour?: boolean;
  placeholder?: string;
  clearable?: boolean;
  disabled?: boolean;
  required?: boolean;
  className?: string;
  "aria-label"?: string;
}

export function TimePicker({
  id,
  name,
  value = "",
  onChange,
  minuteStep = 5,
  use12Hour = true,
  placeholder = "Pick a time",
  clearable = true,
  disabled = false,
  required = false,
  className,
  "aria-label": ariaLabel,
}: TimePickerProps) {
  const [open, setOpen] = React.useState(false);
  const display = value ? formatTimeDisplay(value, use12Hour) : "";

  return (
    <div className={cn("relative w-full", className)}>
      {name || required ? (
        <input
          type="text"
          tabIndex={-1}
          aria-hidden="true"
          name={name}
          required={required}
          value={value}
          onChange={() => {}}
          className="pointer-events-none absolute inset-0 h-full w-full opacity-0"
        />
      ) : null}

      <PopoverPrimitive.Root open={open} onOpenChange={(next) => !disabled && setOpen(next)}>
        <PopoverPrimitive.Trigger asChild>
          <button
            id={id}
            type="button"
            disabled={disabled}
            aria-label={ariaLabel}
            className={cn(
              "flex h-9 w-full items-center justify-between gap-2 rounded-md border border-input bg-card px-3 text-left text-sm shadow-2xs transition-colors hover:border-border-strong focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:cursor-not-allowed disabled:opacity-50",
              open && "border-primary ring-2 ring-ring/30"
            )}
          >
            <span className="flex min-w-0 items-center gap-2">
              <Clock className="h-4 w-4 shrink-0 text-muted-foreground" />
              <span
                className={cn(
                  "truncate font-mono text-xs tabular-nums",
                  !display && "font-sans text-sm text-muted-foreground"
                )}
              >
                {display || placeholder}
              </span>
            </span>
            {clearable && value && !disabled ? (
              <span
                role="button"
                tabIndex={-1}
                aria-label="Clear time"
                onClick={(e) => {
                  e.stopPropagation();
                  onChange?.("");
                }}
                className="rounded p-0.5 text-muted-foreground hover:bg-muted hover:text-foreground"
              >
                <X className="h-3.5 w-3.5" />
              </span>
            ) : null}
          </button>
        </PopoverPrimitive.Trigger>

        <PopoverPrimitive.Portal>
          <PopoverPrimitive.Content
            align="start"
            sideOffset={5}
            className="z-[70] w-[228px] rounded-lg border border-border bg-popover text-popover-foreground shadow-md outline-none"
          >
            <TimeColumns
              value={value || "09:00"}
              onChange={(next) => onChange?.(next)}
              minuteStep={minuteStep}
              use12Hour={use12Hour}
            />
            <div className="flex items-center justify-between border-t border-border bg-muted/25 px-3 py-2">
              <Button
                type="button"
                size="sm"
                variant="ghost"
                className="h-7 px-2 text-xs"
                onClick={() => {
                  const now = new Date();
                  onChange?.(formatTime24(now.getHours(), now.getMinutes()));
                }}
              >
                Now
              </Button>
              <Button
                type="button"
                size="sm"
                className="h-7 px-3 text-xs"
                onClick={() => setOpen(false)}
              >
                Done
              </Button>
            </div>
          </PopoverPrimitive.Content>
        </PopoverPrimitive.Portal>
      </PopoverPrimitive.Root>
    </div>
  );
}

// ---------------------------------------------------------------------------
// 3. DateTimePicker (YYYY-MM-DDTHH:mm)
// ---------------------------------------------------------------------------

export interface DateTimePickerProps {
  id?: string;
  name?: string;
  value?: string;
  onChange?: (value: string) => void;
  minDate?: string;
  maxDate?: string;
  minuteStep?: number;
  use12Hour?: boolean;
  placeholder?: string;
  clearable?: boolean;
  disabled?: boolean;
  required?: boolean;
  className?: string;
  "aria-label"?: string;
}

export function DateTimePicker({
  id,
  name,
  value = "",
  onChange,
  minDate,
  maxDate,
  minuteStep = 5,
  use12Hour = true,
  placeholder = "Pick date & time",
  clearable = true,
  disabled = false,
  required = false,
  className,
  "aria-label": ariaLabel,
}: DateTimePickerProps) {
  const [datePart, timePartRaw] = value.split("T");
  const selectedDate = parseIsoDate(datePart);
  const timePart = timePartRaw ? timePartRaw.slice(0, 5) : "09:00";

  const [open, setOpen] = React.useState(false);
  const [viewMonth, setViewMonth] = React.useState<Date>(
    () => selectedDate ?? new Date()
  );

  React.useEffect(() => {
    if (open && selectedDate) setViewMonth(selectedDate);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open]);

  const emitCombined = (d: Date, t: string) => {
    onChange?.(`${formatIsoDate(d)}T${t}`);
  };

  const display =
    selectedDate && value
      ? `${format(selectedDate, "MMM dd, yyyy")} · ${formatTimeDisplay(timePart, use12Hour)}`
      : "";

  return (
    <div className={cn("relative w-full", className)}>
      {name || required ? (
        <input
          type="text"
          tabIndex={-1}
          aria-hidden="true"
          name={name}
          required={required}
          value={value}
          onChange={() => {}}
          className="pointer-events-none absolute inset-0 h-full w-full opacity-0"
        />
      ) : null}

      <PopoverPrimitive.Root open={open} onOpenChange={(next) => !disabled && setOpen(next)}>
        <PopoverPrimitive.Trigger asChild>
          <button
            id={id}
            type="button"
            disabled={disabled}
            aria-label={ariaLabel}
            className={cn(
              "flex h-9 w-full items-center justify-between gap-2 rounded-md border border-input bg-card px-3 text-left text-sm shadow-2xs transition-colors hover:border-border-strong focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:cursor-not-allowed disabled:opacity-50",
              open && "border-primary ring-2 ring-ring/30"
            )}
          >
            <span className="flex min-w-0 items-center gap-2">
              <CalendarClock className="h-4 w-4 shrink-0 text-muted-foreground" />
              <span
                className={cn(
                  "truncate tabular-nums",
                  !display && "text-muted-foreground"
                )}
              >
                {display || placeholder}
              </span>
            </span>
            {clearable && value && !disabled ? (
              <span
                role="button"
                tabIndex={-1}
                aria-label="Clear date and time"
                onClick={(e) => {
                  e.stopPropagation();
                  onChange?.("");
                }}
                className="rounded p-0.5 text-muted-foreground hover:bg-muted hover:text-foreground"
              >
                <X className="h-3.5 w-3.5" />
              </span>
            ) : null}
          </button>
        </PopoverPrimitive.Trigger>

        <PopoverPrimitive.Portal>
          <PopoverPrimitive.Content
            align="start"
            sideOffset={5}
            className="z-[70] max-w-[calc(100vw-2rem)] rounded-lg border border-border bg-popover text-popover-foreground shadow-md outline-none"
          >
            <div className="flex flex-col divide-y divide-border sm:flex-row sm:divide-x sm:divide-y-0">
              <CalendarGrid
                month={viewMonth}
                onMonthChange={setViewMonth}
                selected={selectedDate}
                minDate={parseIsoDate(minDate)}
                maxDate={parseIsoDate(maxDate)}
                onSelectDay={(day) => emitCombined(day, timePart)}
              />
              <div className="w-full sm:w-[216px]">
                <TimeColumns
                  value={timePart}
                  onChange={(nextTime) =>
                    emitCombined(selectedDate ?? new Date(), nextTime)
                  }
                  minuteStep={minuteStep}
                  use12Hour={use12Hour}
                />
              </div>
            </div>
            <div className="flex items-center justify-between border-t border-border bg-muted/25 px-3 py-2">
              <Button
                type="button"
                size="sm"
                variant="ghost"
                className="h-7 px-2 text-xs"
                onClick={() => {
                  const now = new Date();
                  setViewMonth(now);
                  emitCombined(now, formatTime24(now.getHours(), now.getMinutes()));
                }}
              >
                Now
              </Button>
              <div className="flex items-center gap-1.5">
                {clearable ? (
                  <Button
                    type="button"
                    size="sm"
                    variant="ghost"
                    className="h-7 px-2 text-xs text-muted-foreground"
                    onClick={() => {
                      onChange?.("");
                      setOpen(false);
                    }}
                  >
                    Clear
                  </Button>
                ) : null}
                <Button
                  type="button"
                  size="sm"
                  className="h-7 px-3 text-xs"
                  onClick={() => setOpen(false)}
                >
                  Apply
                </Button>
              </div>
            </div>
          </PopoverPrimitive.Content>
        </PopoverPrimitive.Portal>
      </PopoverPrimitive.Root>
    </div>
  );
}

// ---------------------------------------------------------------------------
// 4. DateRangePicker ({ from: YYYY-MM-DD, to: YYYY-MM-DD })
// ---------------------------------------------------------------------------

export interface DateRangeValue {
  from: string;
  to: string;
}

export interface DateRangePickerProps {
  value: DateRangeValue;
  onChange: (next: DateRangeValue) => void;
  placeholder?: string;
  disabled?: boolean;
  className?: string;
}

export function DateRangePicker({
  value,
  onChange,
  placeholder = "Filter by date range",
  disabled = false,
  className,
}: DateRangePickerProps) {
  const fromDate = parseIsoDate(value.from);
  const toDate = parseIsoDate(value.to);
  const [open, setOpen] = React.useState(false);
  const [viewMonth, setViewMonth] = React.useState<Date>(() => fromDate ?? new Date());

  const handleDaySelect = (day: Date) => {
    const iso = formatIsoDate(day);
    if (!fromDate || (fromDate && toDate)) {
      onChange({ from: iso, to: "" });
      return;
    }
    if (isBefore(day, fromDate)) {
      onChange({ from: iso, to: formatIsoDate(fromDate) });
    } else {
      onChange({ from: formatIsoDate(fromDate), to: iso });
    }
  };

  const applyPreset = (daysBack: number | "month") => {
    const today = new Date();
    const start =
      daysBack === "month"
        ? startOfMonth(today)
        : daysBack === 0
          ? today
          : subDays(today, daysBack - 1);
    setViewMonth(start);
    onChange({ from: formatIsoDate(start), to: formatIsoDate(today) });
    setOpen(false);
  };

  const label =
    fromDate && toDate
      ? `${format(fromDate, "MMM dd")} – ${format(toDate, "MMM dd, yyyy")}`
      : fromDate
        ? `From ${format(fromDate, "MMM dd, yyyy")}`
        : "";

  return (
    <PopoverPrimitive.Root open={open} onOpenChange={(next) => !disabled && setOpen(next)}>
      <PopoverPrimitive.Trigger asChild>
        <button
          type="button"
          disabled={disabled}
          className={cn(
            "flex h-9 items-center justify-between gap-2 rounded-md border border-input bg-card px-3 text-left text-xs shadow-2xs transition-colors hover:border-border-strong focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:cursor-not-allowed disabled:opacity-50",
            open && "border-primary ring-2 ring-ring/30",
            className
          )}
        >
          <span className="flex min-w-0 items-center gap-2">
            <CalendarRange className="h-3.5 w-3.5 shrink-0 text-muted-foreground" />
            <span className={cn("truncate tabular-nums", !label && "text-muted-foreground")}>
              {label || placeholder}
            </span>
          </span>
          {(value.from || value.to) && !disabled ? (
            <span
              role="button"
              tabIndex={-1}
              aria-label="Clear date range"
              onClick={(e) => {
                e.stopPropagation();
                onChange({ from: "", to: "" });
              }}
              className="rounded p-0.5 text-muted-foreground hover:bg-muted hover:text-foreground"
            >
              <X className="h-3.5 w-3.5" />
            </span>
          ) : null}
        </button>
      </PopoverPrimitive.Trigger>

      <PopoverPrimitive.Portal>
        <PopoverPrimitive.Content
          align="end"
          sideOffset={5}
          className="z-[70] max-w-[calc(100vw-2rem)] rounded-lg border border-border bg-popover text-popover-foreground shadow-md outline-none"
        >
          <div className="flex flex-col divide-y divide-border sm:flex-row sm:divide-x sm:divide-y-0">
            <div className="flex flex-row flex-wrap gap-1 p-2.5 sm:w-36 sm:flex-col">
              <p className="hidden px-2 pb-1 text-[10px] font-semibold uppercase tracking-wider text-muted-foreground sm:block">
                Quick Ranges
              </p>
              <Button
                type="button"
                size="sm"
                variant="ghost"
                className="h-7 justify-start px-2 text-xs"
                onClick={() => applyPreset(0)}
              >
                Today
              </Button>
              <Button
                type="button"
                size="sm"
                variant="ghost"
                className="h-7 justify-start px-2 text-xs"
                onClick={() => applyPreset(7)}
              >
                Last 7 Days
              </Button>
              <Button
                type="button"
                size="sm"
                variant="ghost"
                className="h-7 justify-start px-2 text-xs"
                onClick={() => applyPreset(30)}
              >
                Last 30 Days
              </Button>
              <Button
                type="button"
                size="sm"
                variant="ghost"
                className="h-7 justify-start px-2 text-xs"
                onClick={() => applyPreset("month")}
              >
                This Month
              </Button>
              <Button
                type="button"
                size="sm"
                variant="ghost"
                className="h-7 justify-start px-2 text-xs text-muted-foreground"
                onClick={() => {
                  onChange({ from: "", to: "" });
                  setOpen(false);
                }}
              >
                Reset
              </Button>
            </div>
            <CalendarGrid
              month={viewMonth}
              onMonthChange={setViewMonth}
              rangeStart={fromDate}
              rangeEnd={toDate}
              onSelectDay={handleDaySelect}
            />
          </div>
        </PopoverPrimitive.Content>
      </PopoverPrimitive.Portal>
    </PopoverPrimitive.Root>
  );
}
