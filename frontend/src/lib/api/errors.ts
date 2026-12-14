export type ApiErrorCode =
  | "AUTHENTICATION_REQUIRED"
  | "INVALID_CREDENTIALS"
  | "TOKEN_EXPIRED"
  | "PERMISSION_DENIED"
  | "LIMIT_EXCEEDED"
  | "TENANT_NOT_FOUND"
  | "TENANT_SUSPENDED"
  | "TENANT_READ_ONLY"
  | "PRODUCT_NOT_FOUND"
  | "INSUFFICIENT_STOCK"
  | "PAYMENT_FAILED"
  | "VALIDATION_ERROR"
  | "DUPLICATE_RESOURCE"
  | "NOT_FOUND"
  | "RATE_LIMIT_EXCEEDED"
  | "INVALID_CURSOR"
  | "INTERNAL_SERVER_ERROR"
  | string;

export interface ApiEnvelope<T = unknown> {
  success: boolean;
  message?: string;
  data?: T;
  error_code?: ApiErrorCode;
  errors?: Record<string, string[]> | string[];
}

export interface CursorPaginationMeta {
  has_next: boolean;
  has_previous: boolean;
  page_size: number;
  next_cursor?: string;
  previous_cursor?: string;
}

export interface ListPayload<T> {
  items: T[];
  pagination?: CursorPaginationMeta;
  meta?: Record<string, unknown>;
}

export class ApiError extends Error {
  status: number;
  code: ApiErrorCode;
  fieldErrors: Record<string, string[]>;

  constructor(
    message: string,
    status: number,
    code: ApiErrorCode = "INTERNAL_SERVER_ERROR",
    fieldErrors: Record<string, string[]> = {}
  ) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.fieldErrors = fieldErrors;
  }
}

export function normalizeFieldErrors(
  errors: ApiEnvelope["errors"]
): Record<string, string[]> {
  if (!errors) return {};
  if (Array.isArray(errors)) {
    return { non_field_errors: errors.map(String) };
  }
  const out: Record<string, string[]> = {};
  for (const [k, v] of Object.entries(errors)) {
    out[k] = Array.isArray(v) ? v.map(String) : [String(v)];
  }
  return out;
}

export function collectErrorMessages(err: unknown): string[] {
  if (err instanceof ApiError) {
    const fieldMsgs = Object.values(err.fieldErrors).flat().filter(Boolean);
    return fieldMsgs.length > 0 ? fieldMsgs : [err.message];
  }
  if (err instanceof Error) return [err.message];
  return ["An unexpected error occurred."];
}

export function extractListItems<T>(data: unknown): T[] {
  if (Array.isArray(data)) return data as T[];
  if (data && typeof data === "object" && "items" in data) {
    const items = (data as { items?: unknown }).items;
    return Array.isArray(items) ? (items as T[]) : [];
  }
  return [];
}

export function extractPagination(data: unknown): CursorPaginationMeta | undefined {
  if (data && typeof data === "object" && "pagination" in data) {
    return (data as { pagination?: CursorPaginationMeta }).pagination;
  }
  return undefined;
}
