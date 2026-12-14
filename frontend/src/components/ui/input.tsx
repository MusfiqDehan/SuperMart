"use client";

import * as React from "react";
import { Eye, EyeOff } from "lucide-react";
import { cn } from "@/lib/utils/cn";
import {
  DatePicker,
  DateTimePicker,
  TimePicker,
} from "@/components/ui/date-time-picker";

export interface InputProps extends React.InputHTMLAttributes<HTMLInputElement> {
  hidePasswordToggle?: boolean;
}

function emitSyntheticInputChange(
  onChange: React.ChangeEventHandler<HTMLInputElement> | undefined,
  value: string,
  name?: string
) {
  if (!onChange) return;
  const synthetic = {
    target: { value, name: name ?? "" },
    currentTarget: { value, name: name ?? "" },
  } as unknown as React.ChangeEvent<HTMLInputElement>;
  onChange(synthetic);
}

export const Input = React.forwardRef<HTMLInputElement, InputProps>(
  (
    {
      className,
      type,
      hidePasswordToggle = false,
      disabled,
      value,
      defaultValue,
      onChange,
      name,
      id,
      required,
      placeholder,
      min,
      max,
      "aria-label": ariaLabel,
      ...props
    },
    ref
  ) => {
    const [showPassword, setShowPassword] = React.useState(false);
    const [uncontrolledTemporal, setUncontrolledTemporal] = React.useState(
      () => (defaultValue !== undefined && defaultValue !== null ? String(defaultValue) : "")
    );

    if (type === "date" || type === "time" || type === "datetime-local") {
      const currentVal =
        value !== undefined && value !== null ? String(value) : uncontrolledTemporal;
      const handleTemporal = (next: string) => {
        if (value === undefined) setUncontrolledTemporal(next);
        emitSyntheticInputChange(onChange, next, name);
      };

      if (type === "date") {
        return (
          <DatePicker
            id={id}
            name={name}
            value={currentVal}
            onChange={handleTemporal}
            minDate={typeof min === "string" ? min : undefined}
            maxDate={typeof max === "string" ? max : undefined}
            placeholder={placeholder || "Pick a date"}
            disabled={disabled}
            required={required}
            className={className}
            aria-label={ariaLabel}
          />
        );
      }

      if (type === "time") {
        return (
          <TimePicker
            id={id}
            name={name}
            value={currentVal}
            onChange={handleTemporal}
            placeholder={placeholder || "Pick a time"}
            disabled={disabled}
            required={required}
            className={className}
            aria-label={ariaLabel}
          />
        );
      }

      return (
        <DateTimePicker
          id={id}
          name={name}
          value={currentVal}
          onChange={handleTemporal}
          minDate={typeof min === "string" ? min : undefined}
          maxDate={typeof max === "string" ? max : undefined}
          placeholder={placeholder || "Pick date & time"}
          disabled={disabled}
          required={required}
          className={className}
          aria-label={ariaLabel}
        />
      );
    }

    const isPassword = type === "password" && !hidePasswordToggle;
    const effectiveType = isPassword && showPassword ? "text" : type;

    if (!isPassword) {
      return (
        <input
          id={id}
          name={name}
          type={effectiveType}
          value={value}
          defaultValue={defaultValue}
          onChange={onChange}
          disabled={disabled}
          required={required}
          placeholder={placeholder}
          min={min}
          max={max}
          aria-label={ariaLabel}
          className={cn(
            "flex h-9 w-full rounded-sm border border-input bg-card px-3 py-1.5 text-sm text-foreground transition-colors file:border-0 file:bg-transparent file:text-sm file:font-medium placeholder:text-muted-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:cursor-not-allowed disabled:opacity-50",
            className
          )}
          ref={ref}
          {...props}
        />
      );
    }

    return (
      <div className="relative w-full">
        <input
          id={id}
          name={name}
          type={effectiveType}
          value={value}
          defaultValue={defaultValue}
          onChange={onChange}
          disabled={disabled}
          required={required}
          placeholder={placeholder}
          min={min}
          max={max}
          aria-label={ariaLabel}
          className={cn(
            "flex h-9 w-full rounded-sm border border-input bg-card px-3 py-1.5 pr-10 text-sm text-foreground transition-colors file:border-0 file:bg-transparent file:text-sm file:font-medium placeholder:text-muted-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:cursor-not-allowed disabled:opacity-50",
            className
          )}
          ref={ref}
          {...props}
        />
        <button
          type="button"
          disabled={disabled}
          onClick={() => setShowPassword((prev) => !prev)}
          aria-label={showPassword ? "Hide password" : "Show password"}
          aria-pressed={showPassword}
          tabIndex={-1}
          className="absolute right-2.5 top-1/2 -translate-y-1/2 rounded p-0.5 text-muted-foreground transition-colors hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:cursor-not-allowed disabled:opacity-50"
        >
          {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
        </button>
      </div>
    );
  }
);
Input.displayName = "Input";
