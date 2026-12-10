import { useCallback, useMemo } from "react";
import { useSearchParams } from "react-router-dom";

import {
  PROCESSING_STATUSES,
  TICKET_CATEGORIES,
  TICKET_PRIORITIES,
  TICKET_STATES,
  type ProcessingStatus,
  type ResolutionType,
  type TicketCategory,
  type TicketFilters,
  type TicketPriority,
  type TicketSort,
  type TicketState,
} from "@/api/contracts";

export const DEFAULT_TICKET_FILTERS: TicketFilters = {
  q: "",
  state: "",
  category: "",
  priority: "",
  resolution_type: "",
  processing_status: "",
  sort: "updated_at_desc",
  page: 1,
  page_size: 20,
};

const SORTS: TicketSort[] = [
  "updated_at_desc",
  "updated_at_asc",
  "created_desc",
  "created_asc",
  "priority_desc",
];

const RESOLUTION_VALUES = ["AI", "Human"] as const;
const PAGE_SIZES = [20, 50, 100];

function pick<T extends string>(
  value: string | null,
  allowed: readonly T[],
): T | "" {
  if (value && (allowed as readonly string[]).includes(value))
    return value as T;
  return "";
}

function pickRequired<T extends string>(
  value: string | null,
  allowed: readonly T[],
  fallback: T,
): T {
  if (value && (allowed as readonly string[]).includes(value))
    return value as T;
  return fallback;
}

export function useTicketFilters() {
  const [searchParams, setSearchParams] = useSearchParams();

  const filters: TicketFilters = useMemo(() => {
    const requestedPageSize = Number(searchParams.get("page_size") ?? "20");
    return {
      q: searchParams.get("q") ?? "",
      state: pick(searchParams.get("state"), TICKET_STATES) as TicketState | "",
      category: pick(searchParams.get("category"), TICKET_CATEGORIES) as
        TicketCategory | "",
      priority: pick(searchParams.get("priority"), TICKET_PRIORITIES) as
        TicketPriority | "",
      resolution_type: pick(
        searchParams.get("resolution_type"),
        RESOLUTION_VALUES,
      ) as ResolutionType | "",
      processing_status: pick(
        searchParams.get("processing_status"),
        PROCESSING_STATUSES,
      ) as ProcessingStatus | "",
      sort: pickRequired(searchParams.get("sort"), SORTS, "updated_at_desc"),
      page: Math.max(
        1,
        Number.parseInt(searchParams.get("page") ?? "1", 10) || 1,
      ),
      page_size: PAGE_SIZES.includes(requestedPageSize)
        ? requestedPageSize
        : 20,
    };
  }, [searchParams]);

  const updateFilters = useCallback(
    (patch: Partial<TicketFilters>) => {
      const next = new URLSearchParams(searchParams);
      const merged: TicketFilters = { ...filters, ...patch };

      const patchKeys = Object.keys(patch);
      const onlyPaging = patchKeys.every(
        (k) => k === "page" || k === "page_size",
      );
      if (!onlyPaging) merged.page = 1;
      if (patch.page_size !== undefined && patch.page === undefined)
        merged.page = 1;

      const setOrDelete = (
        key: keyof TicketFilters,
        value: string | number,
      ) => {
        const defaultValue = DEFAULT_TICKET_FILTERS[key];
        if (value === "" || value === defaultValue) next.delete(key);
        else next.set(key, String(value));
      };

      setOrDelete("q", merged.q.trim() === "" ? "" : merged.q);
      setOrDelete("state", merged.state);
      setOrDelete("category", merged.category);
      setOrDelete("priority", merged.priority);
      setOrDelete("resolution_type", merged.resolution_type);
      setOrDelete("processing_status", merged.processing_status);
      setOrDelete("sort", merged.sort);
      setOrDelete("page_size", merged.page_size);

      // `page` is 1-based; page 1 is the default.
      if (merged.page > 1) next.set("page", String(merged.page));
      else next.delete("page");

      setSearchParams(next, { replace: true });
    },
    [filters, searchParams, setSearchParams],
  );

  const resetFilters = useCallback(() => {
    setSearchParams(new URLSearchParams(), { replace: true });
  }, [setSearchParams]);

  return { filters, updateFilters, resetFilters };
}
