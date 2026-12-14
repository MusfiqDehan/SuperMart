"use client";

import { useCallback, useState } from "react";

export type CursorDirection = "next" | "prev" | "first";

export function useCursorPagination(initialPageSize = 10) {
  const [cursor, setCursor] = useState<string | undefined>(undefined);
  const [pageSize, setPageSize] = useState<number>(initialPageSize);
  const [pageNumber, setPageNumber] = useState<number>(1);

  const onCursorChange = useCallback(
    (nextCursor: string | undefined, direction?: CursorDirection) => {
      setCursor(nextCursor);
      if (direction === "first" || !nextCursor) {
        setPageNumber(1);
      } else if (direction === "next") {
        setPageNumber((p) => p + 1);
      } else if (direction === "prev") {
        setPageNumber((p) => Math.max(1, p - 1));
      }
    },
    []
  );

  const onPageSizeChange = useCallback((nextSize: number) => {
    setPageSize(nextSize);
    setCursor(undefined);
    setPageNumber(1);
  }, []);

  const reset = useCallback(() => {
    setCursor(undefined);
    setPageNumber(1);
  }, []);

  return {
    cursor,
    pageSize,
    pageNumber,
    onCursorChange,
    onPageSizeChange,
    reset,
  };
}
