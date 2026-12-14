import { format, formatDistanceToNow, isValid, parseISO } from "date-fns";

export function formatCurrency(
  amount: string | number | null | undefined,
  currency = "USD"
): string {
  const numeric = typeof amount === "number" ? amount : Number(amount ?? 0);
  const safe = Number.isFinite(numeric) ? numeric : 0;
  try {
    return new Intl.NumberFormat("en-US", {
      style: "currency",
      currency: currency || "USD",
      minimumFractionDigits: 2,
      maximumFractionDigits: 2,
    }).format(safe);
  } catch {
    return `${currency || "USD"} ${safe.toFixed(2)}`;
  }
}

export const formatMoney = formatCurrency;

export function formatNumber(value: string | number | null | undefined): string {
  const numeric = typeof value === "number" ? value : Number(value ?? 0);
  if (!Number.isFinite(numeric)) return "0";
  return new Intl.NumberFormat("en-US").format(numeric);
}

export function formatDate(
  input: string | Date | null | undefined,
  pattern = "MMM d, yyyy"
): string {
  if (!input) return "—";
  const date = typeof input === "string" ? parseISO(input) : input;
  if (!isValid(date)) return "—";
  return format(date, pattern);
}

export function formatDateTime(input: string | Date | null | undefined): string {
  return formatDate(input, "MMM d, yyyy HH:mm");
}

export function formatRelativeTime(input: string | Date | null | undefined): string {
  if (!input) return "—";
  const date = typeof input === "string" ? parseISO(input) : input;
  if (!isValid(date)) return "—";
  return formatDistanceToNow(date, { addSuffix: true });
}

export function mediaUrl(path: string | null | undefined): string {
  if (!path) return "";
  if (path.startsWith("http://") || path.startsWith("https://") || path.startsWith("data:")) {
    return path;
  }
  if (path.startsWith("/media/")) {
    return `/api${path}`;
  }
  return path;
}
