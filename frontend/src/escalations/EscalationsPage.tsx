import { useQuery } from "@tanstack/react-query";
import { CheckCircle2, Clock, RefreshCw, UserCheck } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";

import {
  apiErrorMessage,
  queryKeys,
  taskflowApi,
  type EscalationFilters,
  type EscalationQueueItem,
  type TicketPriority,
} from "@/api";
import { PageHeader } from "@/components/shared/PageHeader";
import {
  EmptyState,
  ErrorState,
  TableSkeleton,
} from "@/components/shared/States";
import {
  PriorityBadge,
  OwnershipBadge,
  CategoryBadge,
  StatusBadge,
} from "@/components/shared/StatusBadge";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";

const ALL = "all";

function formatAge(seconds: number): string {
  if (seconds < 60) return `${seconds}s`;
  const minutes = Math.floor(seconds / 60);
  if (minutes < 60) return `${minutes}m`;
  const hours = Math.floor(minutes / 60);
  if (hours < 24) return `${hours}h`;
  return `${Math.floor(hours / 24)}d`;
}

function EscalationRow({ item }: { item: EscalationQueueItem }) {
  return (
    <TableRow>
      <TableCell className="max-w-[320px]">
        <Link
          to={`/tickets/${item.ticket_id}`}
          className="block rounded-sm outline-none focus-visible:ring-2 focus-visible:ring-ring"
        >
          <span className="block truncate text-sm font-medium">
            {item.subject || "(no subject)"}
          </span>
          <span className="mt-0.5 block truncate text-xs text-muted-foreground">
            {item.customer_email}
          </span>
        </Link>
      </TableCell>
      <TableCell>
        <PriorityBadge priority={item.priority} />
      </TableCell>
      <TableCell className="hidden md:table-cell">
        <CategoryBadge category={item.category} />
      </TableCell>
      <TableCell className="max-w-[280px]">
        <p className="truncate text-sm">{item.reason_detail}</p>
        <p className="mt-0.5 truncate text-[11px] text-muted-foreground">
          {item.reason_code.replace(/_/g, " ")}
        </p>
      </TableCell>
      <TableCell className="whitespace-nowrap text-xs text-muted-foreground">
        <span className="flex items-center gap-1">
          <Clock className="size-3" aria-hidden="true" />
          {formatAge(item.age_seconds)}
          <span className="sr-only">ago</span>
        </span>
      </TableCell>
      <TableCell className="hidden lg:table-cell">
        <div className="flex flex-wrap items-center gap-1.5">
          <OwnershipBadge ownership={item.ownership_status} />
          {item.assigned_admin_id ? (
            <Badge variant="outline" className="text-[11px]">
              <UserCheck className="size-3" aria-hidden="true" />
              Claimed
            </Badge>
          ) : null}
        </div>
      </TableCell>
      <TableCell className="hidden xl:table-cell">
        <StatusBadge state={item.ticket_state} />
      </TableCell>
      <TableCell className="hidden xl:table-cell">
        <Badge
          variant="outline"
          className={
            item.status === "pending"
              ? "border-tf-warning/40 bg-tf-warning-subtle"
              : item.status === "resolved"
                ? "border-tf-success/30 bg-tf-success-subtle"
                : ""
          }
        >
          {item.status.replace(/_/g, " ")}
        </Badge>
      </TableCell>
      <TableCell className="text-right">
        <Button asChild variant="outline" size="sm">
          <Link to={`/tickets/${item.ticket_id}`}>Review</Link>
        </Button>
      </TableCell>
    </TableRow>
  );
}

export function EscalationsPage() {
  const [status, setStatus] = useState<EscalationFilters["status"]>("");
  const [priority, setPriority] = useState<EscalationFilters["priority"]>("");
  const [page, setPage] = useState(1);

  const filters: EscalationFilters = { status, priority, page, page_size: 20 };

  const query = useQuery({
    queryKey: queryKeys.escalations.list(filters),
    queryFn: () => taskflowApi.listEscalations(filters),
    placeholderData: (previous) => previous,
  });

  const data = query.data;
  const pendingCount = data?.pending_count ?? 0;

  return (
    <div className="space-y-4">
      <PageHeader
        title="Human Escalation Queue"
        description="Tickets that require human judgment, review, or intervention."
        meta={
          <Badge
            variant="outline"
            className="border-tf-warning/40 bg-tf-warning-subtle"
          >
            {pendingCount} pending
          </Badge>
        }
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

      {/* Quick stats */}
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        <div className="rounded-lg border border-border bg-card p-3">
          <p className="text-xs text-muted-foreground">Pending escalations</p>
          <p className="mt-1 text-xl font-semibold tabular-nums">
            {pendingCount}
          </p>
        </div>
        <div className="rounded-lg border border-border bg-card p-3">
          <p className="text-xs text-muted-foreground">In this view</p>
          <p className="mt-1 text-xl font-semibold tabular-nums">
            {data?.total ?? 0}
          </p>
        </div>
        <div className="rounded-lg border border-border bg-card p-3">
          <p className="text-xs text-muted-foreground">Urgent</p>
          <p className="mt-1 text-xl font-semibold tabular-nums">
            {(data?.items ?? []).filter((i) => i.priority === "Urgent").length}
          </p>
        </div>
        <div className="rounded-lg border border-border bg-card p-3">
          <p className="text-xs text-muted-foreground">High priority</p>
          <p className="mt-1 text-xl font-semibold tabular-nums">
            {(data?.items ?? []).filter((i) => i.priority === "High").length}
          </p>
        </div>
      </div>

      {/* Filters */}
      <div className="flex flex-col gap-3 rounded-lg border border-border bg-card p-3 sm:flex-row sm:items-end">
        <div className="min-w-0 space-y-1 sm:w-44">
          <label className="text-xs text-muted-foreground" htmlFor="esc-status">
            Status
          </label>
          <Select
            value={status === "" ? ALL : status}
            onValueChange={(v) => {
              setStatus(v === ALL ? "" : (v as EscalationFilters["status"]));
              setPage(1);
            }}
          >
            <SelectTrigger id="esc-status" className="w-full" size="sm">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value={ALL}>All statuses</SelectItem>
              <SelectItem value="pending">Pending</SelectItem>
              <SelectItem value="acknowledged">Acknowledged</SelectItem>
              <SelectItem value="in_progress">In progress</SelectItem>
              <SelectItem value="resolved">Resolved</SelectItem>
            </SelectContent>
          </Select>
        </div>
        <div className="min-w-0 space-y-1 sm:w-44">
          <label
            className="text-xs text-muted-foreground"
            htmlFor="esc-priority"
          >
            Priority
          </label>
          <Select
            value={priority === "" ? ALL : priority}
            onValueChange={(v) => {
              setPriority(v === ALL ? "" : (v as TicketPriority));
              setPage(1);
            }}
          >
            <SelectTrigger id="esc-priority" className="w-full" size="sm">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value={ALL}>All priorities</SelectItem>
              <SelectItem value="Urgent">Urgent</SelectItem>
              <SelectItem value="High">High</SelectItem>
              <SelectItem value="Medium">Medium</SelectItem>
              <SelectItem value="Low">Low</SelectItem>
            </SelectContent>
          </Select>
        </div>
      </div>

      {query.isError && !data ? (
        <ErrorState
          title="Couldn’t load escalations"
          message={apiErrorMessage(query.error)}
          onRetry={() => void query.refetch()}
        />
      ) : query.isLoading ? (
        <div className="rounded-lg border border-border bg-card">
          <TableSkeleton rows={6} columns={5} />
        </div>
      ) : data && data.items.length === 0 ? (
        <EmptyState
          title="No escalations"
          description={
            status || priority
              ? "No escalations match your filters."
              : "Cases requiring human review will appear here."
          }
          icon={<CheckCircle2 className="size-5" />}
        />
      ) : data ? (
        <div className="space-y-3">
          <div className="overflow-x-auto rounded-lg border border-border bg-card">
            <Table>
              <TableHeader>
                <TableRow className="hover:bg-transparent">
                  <TableHead className="min-w-[260px]">Ticket</TableHead>
                  <TableHead>Priority</TableHead>
                  <TableHead className="hidden md:table-cell">
                    Category
                  </TableHead>
                  <TableHead className="min-w-[220px]">
                    Escalation reason
                  </TableHead>
                  <TableHead>Age</TableHead>
                  <TableHead className="hidden lg:table-cell">
                    Ownership
                  </TableHead>
                  <TableHead className="hidden xl:table-cell">
                    Ticket status
                  </TableHead>
                  <TableHead className="hidden xl:table-cell">
                    Queue status
                  </TableHead>
                  <TableHead className="w-20">
                    <span className="sr-only">Actions</span>
                  </TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {data.items.map((item) => (
                  <EscalationRow key={item.id} item={item} />
                ))}
              </TableBody>
            </Table>
          </div>

          {data.total_pages > 1 ? (
            <div className="flex items-center justify-between">
              <p className="text-xs text-muted-foreground">
                Page {data.page} of {data.total_pages} · {data.total} total
              </p>
              <div className="flex gap-1">
                <Button
                  variant="outline"
                  size="sm"
                  disabled={data.page <= 1}
                  onClick={() => setPage((p) => p - 1)}
                >
                  Previous
                </Button>
                <Button
                  variant="outline"
                  size="sm"
                  disabled={data.page >= data.total_pages}
                  onClick={() => setPage((p) => p + 1)}
                >
                  Next
                </Button>
              </div>
            </div>
          ) : null}
        </div>
      ) : null}
    </div>
  );
}
