import { ChevronRight } from "lucide-react";
import { Link } from "react-router-dom";

import type { TicketSummary } from "@/api/contracts";
import {
  CategoryBadge,
  OwnershipBadge,
  PriorityBadge,
  ProcessingBadge,
  ResolutionBadge,
  StatusBadge,
} from "@/components/shared/StatusBadge";
import { TimeAgo } from "@/components/shared/TimeAgo";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";

export function TicketTable({ tickets }: { tickets: TicketSummary[] }) {
  return (
    <div className="overflow-x-auto rounded-lg border border-border bg-card">
      <Table>
        <TableHeader>
          <TableRow className="hover:bg-transparent">
            <TableHead className="min-w-[280px]">Ticket</TableHead>
            <TableHead className="hidden lg:table-cell">Category</TableHead>
            <TableHead>Priority</TableHead>
            <TableHead>Status</TableHead>
            <TableHead className="hidden md:table-cell">Handling</TableHead>
            <TableHead className="hidden xl:table-cell">Resolution</TableHead>
            <TableHead className="hidden sm:table-cell">
              Last activity
            </TableHead>
            <TableHead className="w-8">
              <span className="sr-only">Open</span>
            </TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {tickets.map((ticket) => (
            <TableRow key={ticket.id} className="group">
              <TableCell className="max-w-[340px]">
                <Link
                  to={`/tickets/${ticket.id}`}
                  className="block rounded-sm outline-none focus-visible:ring-2 focus-visible:ring-ring"
                >
                  <span className="block truncate text-sm font-medium text-foreground group-hover:text-foreground">
                    {ticket.subject || "(no subject)"}
                  </span>
                  <span className="mt-0.5 block truncate text-xs text-muted-foreground">
                    {ticket.customer_display_name ?? ticket.customer_email}
                    {ticket.customer_display_name
                      ? ` · ${ticket.customer_email}`
                      : ""}
                  </span>
                  {ticket.conversation_preview ? (
                    <span className="mt-0.5 block truncate text-xs text-muted-foreground/80">
                      {ticket.conversation_preview}
                    </span>
                  ) : null}
                </Link>
              </TableCell>
              <TableCell className="hidden lg:table-cell">
                <CategoryBadge category={ticket.category} />
              </TableCell>
              <TableCell>
                <div className="flex flex-wrap items-center gap-1.5">
                  <PriorityBadge priority={ticket.priority} />
                </div>
              </TableCell>
              <TableCell>
                <div className="flex flex-wrap items-center gap-1.5">
                  <StatusBadge state={ticket.state} />
                  <ProcessingBadge status={ticket.processing_status} />
                </div>
              </TableCell>
              <TableCell className="hidden md:table-cell">
                <OwnershipBadge ownership={ticket.ownership_status} />
              </TableCell>
              <TableCell className="hidden xl:table-cell">
                <ResolutionBadge resolutionType={ticket.resolution_type} />
              </TableCell>
              <TableCell className="hidden whitespace-nowrap text-xs text-muted-foreground sm:table-cell">
                <TimeAgo iso={ticket.last_activity_at} />
              </TableCell>
              <TableCell className="w-8 p-2 text-right">
                <Link
                  to={`/tickets/${ticket.id}`}
                  className="inline-flex size-7 items-center justify-center rounded-md text-muted-foreground transition-colors hover:bg-muted hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                  aria-label={`Open ticket: ${ticket.subject}`}
                >
                  <ChevronRight className="size-4" aria-hidden="true" />
                </Link>
              </TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </div>
  );
}
