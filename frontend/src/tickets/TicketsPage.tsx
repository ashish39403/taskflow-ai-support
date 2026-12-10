import { useQuery } from "@tanstack/react-query";
import { ChevronLeft, ChevronRight, Inbox, RefreshCw } from "lucide-react";

import { queryKeys, taskflowApi, apiErrorMessage } from "@/api";
import { PageHeader } from "@/components/shared/PageHeader";
import {
  EmptyState,
  ErrorState,
  StaleDataNotice,
  TableSkeleton,
} from "@/components/shared/States";
import { Button } from "@/components/ui/button";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";

import { TicketFiltersBar } from "./TicketFilters";
import { TicketTable } from "./TicketTable";
import { useTicketFilters } from "./useTicketFilters";

export function TicketsPage() {
  const { filters, updateFilters, resetFilters } = useTicketFilters();

  const query = useQuery({
    queryKey: queryKeys.tickets.list(filters),
    queryFn: () => taskflowApi.listTickets(filters),
    placeholderData: (previous) => previous,
  });

  const data = query.data;
  const hasActiveFilters =
    filters.q !== "" ||
    filters.state !== "" ||
    filters.category !== "" ||
    filters.priority !== "" ||
    filters.resolution_type !== "" ||
    filters.processing_status !== "";

  return (
    <div className="space-y-4">
      <PageHeader
        title="Inbox"
        description="Search, filter, and open customer support tickets."
        actions={
          <Button
            variant="outline"
            size="sm"
            onClick={() => void query.refetch()}
            disabled={query.isFetching}
          >
            <RefreshCw
              className={
                query.isFetching ? "size-3.5 animate-spin" : "size-3.5"
              }
              aria-hidden="true"
            />
            Refresh
          </Button>
        }
      />

      <TicketFiltersBar
        filters={filters}
        onChange={updateFilters}
        onReset={resetFilters}
      />

      {query.isError && !data ? (
        <ErrorState
          title="Couldn’t load tickets"
          message={apiErrorMessage(query.error)}
          onRetry={() => void query.refetch()}
        />
      ) : query.isLoading ? (
        <div className="rounded-lg border border-border bg-card">
          <TableSkeleton rows={8} columns={6} />
        </div>
      ) : data && data.items.length === 0 ? (
        <EmptyState
          title={
            hasActiveFilters
              ? "No tickets match your filters"
              : "No tickets yet"
          }
          description={
            hasActiveFilters
              ? "Try adjusting or clearing filters."
              : "New customer conversations will appear here."
          }
          icon={<Inbox className="size-5" />}
          action={
            hasActiveFilters ? (
              <Button variant="outline" size="sm" onClick={resetFilters}>
                Clear filters
              </Button>
            ) : undefined
          }
        />
      ) : data ? (
        <div className="space-y-3">
          {query.isError ? (
            <StaleDataNotice onRetry={() => void query.refetch()} />
          ) : null}
          {query.isFetching && data ? (
            <p className="sr-only" role="status">
              Updating results…
            </p>
          ) : null}

          <TicketTable tickets={data.items} />

          <div className="flex flex-col items-center justify-between gap-3 sm:flex-row">
            <p className="text-xs text-muted-foreground" aria-live="polite">
              {data.total === 0
                ? "0 results"
                : `${(data.page - 1) * data.page_size + 1}–${Math.min(
                    data.page * data.page_size,
                    data.total,
                  )} of ${data.total}`}
            </p>
            <div className="flex items-center gap-3">
              <div className="flex items-center gap-2">
                <span className="text-xs text-muted-foreground">Rows</span>
                <Select
                  value={String(filters.page_size)}
                  onValueChange={(v) =>
                    updateFilters({ page_size: Number(v), page: 1 })
                  }
                >
                  <SelectTrigger
                    size="sm"
                    aria-label="Rows per page"
                    className="w-16"
                  >
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="20">20</SelectItem>
                    <SelectItem value="50">50</SelectItem>
                    <SelectItem value="100">100</SelectItem>
                  </SelectContent>
                </Select>
              </div>
              <div className="flex items-center gap-1">
                <Button
                  variant="outline"
                  size="icon-sm"
                  aria-label="Previous page"
                  disabled={data.page <= 1}
                  onClick={() => updateFilters({ page: data.page - 1 })}
                >
                  <ChevronLeft className="size-4" aria-hidden="true" />
                </Button>
                <span className="min-w-16 text-center text-xs tabular-nums text-muted-foreground">
                  {data.page} / {data.total_pages}
                </span>
                <Button
                  variant="outline"
                  size="icon-sm"
                  aria-label="Next page"
                  disabled={data.page >= data.total_pages}
                  onClick={() => updateFilters({ page: data.page + 1 })}
                >
                  <ChevronRight className="size-4" aria-hidden="true" />
                </Button>
              </div>
            </div>
          </div>
        </div>
      ) : null}
    </div>
  );
}
