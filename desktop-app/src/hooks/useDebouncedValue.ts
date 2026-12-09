import { useEffect, useState } from "react";

/**
 * Delay propagating a rapidly-changing value (a search box, typically).
 *
 * Without this, every keystroke in the POS search fired a full network request and
 * a full SQLite rewrite of the result set.
 */
export function useDebouncedValue<T>(value: T, delayMs = 250): T {
  const [debounced, setDebounced] = useState(value);

  useEffect(() => {
    const timer = setTimeout(() => setDebounced(value), delayMs);
    return () => clearTimeout(timer);
  }, [value, delayMs]);

  return debounced;
}
