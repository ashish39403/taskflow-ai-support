import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ArrowLeft,
  CircleAlert,
  History,
  Loader2,
  RefreshCw,
  ShieldAlert,
  UserCheck,
  UserX,
} from "lucide-react";
import { Link, useParams } from "react-router-dom";
import { toast } from "sonner";

import { apiErrorMessage, isApiError, queryKeys, taskflowApi } from "@/api";
import { TicketNotFound } from "@/app/NotFound";
import {
  CategoryBadge,
  OwnershipBadge,
  PriorityBadge,
  ProcessingBadge,
  ResolutionBadge,
  StatusBadge,
} from "@/components/shared/StatusBadge";
import { formatDateTime, TimeAgo } from "@/components/shared/TimeAgo";
import { ConflictState, ErrorState } from "@/components/shared/States";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Separator } from "@/components/ui/separator";
import { Skeleton } from "@/components/ui/skeleton";
import { DraftEditor } from "@/drafts/DraftEditor";

import { EvidenceSection } from "./EvidenceList";
import { MessageItem } from "./MessageItem";

const ESCALATION_REASON_LABELS: Record<string, string> = {
  human_requested: "Customer explicitly requested human support",
  sensitive_security_privacy: "Security or privacy issue requires human review",
  refund_or_billing_dispute: "Refund or billing dispute requires human review",
  unauthorized_action: "Request would require an unauthorized action",
  account_specific_unverified:
    "Account-specific facts without trusted verification",
  attachment_dependent: "Request depends on an attachment",
  unsupported_product_behavior: "Request involves unsupported product behavior",
  insufficient_evidence: "Insufficient approved evidence",
  conflicting_evidence: "Conflicting sources",
  stale_evidence: "Evidence is stale",
  uncertain_classification: "Classification uncertain",
  complex_technical: "Complex technical issue",
  repeated_unresolved: "Repeated unresolved issue",
  prompt_injection: "Prompt injection attempt",
  policy_gate_failed: "Automation policy gate failed",
  human_takeover: "Human operator took control",
  processing_failure: "Processing failure",
  widespread_disruption: "Suspected widespread disruption",
};

function ConversationSkeleton() {
  return (
    <div className="space-y-4" role="status" aria-label="Loading ticket">
      <Skeleton className="h-5 w-32" />
      <Skeleton className="h-7 w-2/3" />
      <Skeleton className="h-4 w-1/3" />
      <Skeleton className="h-40 w-full" />
      <Skeleton className="h-40 w-full" />
    </div>
  );
}

export function ConversationPage() {
  const { ticketId } = useParams<{ ticketId: string }>();
  const queryClient = useQueryClient();
  const id = ticketId ?? "";

  const query = useQuery({
    queryKey: queryKeys.tickets.detail(id),
    queryFn: () => taskflowApi.getTicket(id),
    enabled: Boolean(id),
  });

  const invalidate = () => {
    void queryClient.invalidateQueries({
      queryKey: queryKeys.tickets.detail(id),
    });
    void queryClient.invalidateQueries({ queryKey: queryKeys.tickets.lists() });
    void queryClient.invalidateQueries({ queryKey: queryKeys.escalations.all });
    void queryClient.invalidateQueries({ queryKey: queryKeys.dashboard.all });
  };

  const handleMutationError = (error: unknown, fallback: string) => {
    if (isApiError(error) && error.isConflict) {
      toast.error(error.message || "This ticket changed. Refresh and retry.");
      invalidate();
      return;
    }
    toast.error(apiErrorMessage(error) || fallback);
  };

  const takeControlMutation = useMutation({
    mutationFn: () => taskflowApi.takeControl(id),
    onSuccess: () => {
      toast.success(
        "You now have human control. Automated sending is suppressed.",
      );
      invalidate();
    },
    onError: (error) => handleMutationError(error, "Could not take control."),
  });

  const releaseControlMutation = useMutation({
    mutationFn: () => taskflowApi.releaseControl(id),
    onSuccess: () => {
      toast.success("Control released. No queued draft is sent.");
      invalidate();
    },
    onError: (error) =>
      handleMutationError(error, "Could not release control."),
  });

  const retryMutation = useMutation({
    mutationFn: () => taskflowApi.retryTicket(id),
    onSuccess: (result) => {
      if (result.accepted) toast.success("Retry queued.");
      else
        toast.info(
          result.detail ?? "No safe retry is available for this ticket.",
        );
      invalidate();
    },
    onError: (error) =>
      handleMutationError(error, "Could not retry processing."),
  });

  if (query.isLoading) return <ConversationSkeleton />;
  if (query.isError && !query.data) {
    const notFound = isApiError(query.error) && query.error.status === 404;
    if (notFound) return <TicketNotFound />;
    return (
      <ErrorState
        title="Couldn’t load this ticket"
        message={apiErrorMessage(query.error)}
        onRetry={() => void query.refetch()}
      />
    );
  }

  const ticket = query.data;
  if (!ticket) return <TicketNotFound />;

  const isHuman = ticket.ownership_status === "Human";
  const showConflict = isApiError(query.error) && query.error.isConflict;
  const messages = ticket.messages ?? [];
  const evidence = ticket.evidence ?? [];

  return (
    <div className="space-y-4">
      <div className="flex items-center gap-2">
        <Button
          asChild
          variant="ghost"
          size="sm"
          className="-ml-2 text-muted-foreground"
        >
          <Link to="/tickets">
            <ArrowLeft className="size-3.5" aria-hidden="true" />
            Inbox
          </Link>
        </Button>
      </div>

      {query.isError && query.data ? (
        <ConflictState onRefresh={invalidate} />
      ) : null}
      {showConflict ? <ConflictState onRefresh={invalidate} /> : null}

      {/* ------------------------- header ------------------------- */}
      <header className="rounded-lg border border-border bg-card p-4">
        <div className="flex flex-col gap-3 lg:flex-row lg:items-start lg:justify-between">
          <div className="min-w-0 space-y-2">
            <h1 className="text-lg font-semibold tracking-tight">
              {ticket.subject || "(no subject)"}
            </h1>
            <div className="flex flex-wrap items-center gap-1.5">
              <StatusBadge state={ticket.state} />
              <PriorityBadge priority={ticket.priority} />
              <CategoryBadge category={ticket.category} />
              <OwnershipBadge ownership={ticket.ownership_status} />
              <ResolutionBadge resolutionType={ticket.resolution_type} />
              <ProcessingBadge status={ticket.processing_status} />
            </div>
            <p className="text-xs text-muted-foreground">
              <span className="font-medium text-foreground">
                {ticket.customer.display_name ?? ticket.customer.email_address}
              </span>
              {ticket.customer.display_name
                ? ` · ${ticket.customer.email_address}`
                : ""}
              {" · "}
              <span className="font-mono">{ticket.id}</span>
              {" · "}
              Created <TimeAgo iso={ticket.created_at} />
              {" · "}
              Updated <TimeAgo iso={ticket.updated_at} />
            </p>
          </div>
          <div className="flex shrink-0 flex-wrap items-center gap-2">
            {!isHuman ? (
              <Button
                variant="outline"
                size="sm"
                onClick={() => takeControlMutation.mutate()}
                disabled={
                  takeControlMutation.isPending || ticket.state === "Resolved"
                }
              >
                {takeControlMutation.isPending ? (
                  <Loader2
                    className="size-3.5 animate-spin"
                    aria-hidden="true"
                  />
                ) : (
                  <UserCheck className="size-3.5" aria-hidden="true" />
                )}
                Take control
              </Button>
            ) : (
              <Button
                variant="outline"
                size="sm"
                onClick={() => releaseControlMutation.mutate()}
                disabled={releaseControlMutation.isPending}
              >
                {releaseControlMutation.isPending ? (
                  <Loader2
                    className="size-3.5 animate-spin"
                    aria-hidden="true"
                  />
                ) : (
                  <UserX className="size-3.5" aria-hidden="true" />
                )}
                Release control
              </Button>
            )}
            {(ticket.processing_status === "failed" ||
              ticket.processing_status === "retryable_failed") &&
            ticket.retryable ? (
              <Button
                variant="outline"
                size="sm"
                onClick={() => retryMutation.mutate()}
                disabled={retryMutation.isPending}
              >
                {retryMutation.isPending ? (
                  <Loader2
                    className="size-3.5 animate-spin"
                    aria-hidden="true"
                  />
                ) : (
                  <RefreshCw className="size-3.5" aria-hidden="true" />
                )}
                Retry
              </Button>
            ) : null}
          </div>
        </div>

        {ticket.processing_status === "failed" ||
        ticket.processing_status === "retryable_failed" ? (
          <div className="mt-3 flex items-center gap-2 rounded-md border border-tf-danger/30 bg-tf-danger-subtle px-3 py-2 text-xs">
            <CircleAlert
              className="size-3.5 shrink-0 text-tf-danger"
              aria-hidden="true"
            />
            <span>
              Processing failed
              {ticket.processing_failure_code
                ? ` · ${ticket.processing_failure_code}`
                : ""}
              . Failed processing is not shown as resolved.
              {ticket.retryable
                ? " A safe retry is available."
                : " No safe automatic retry."}
            </span>
          </div>
        ) : null}

        {isHuman ? (
          <p className="mt-3 rounded-md border border-tf-brand/30 bg-tf-brand-subtle px-3 py-2 text-xs text-foreground">
            Human control is active — automated replies are suppressed until you
            release control.
          </p>
        ) : null}
      </header>

      <div className="grid grid-cols-1 gap-4 xl:grid-cols-[minmax(0,1fr)_320px]">
        {/* ----------------------- conversation ----------------------- */}
        <div className="min-w-0 space-y-4">
          <section aria-label="Conversation" className="space-y-3">
            <h2 className="text-sm font-semibold">Conversation</h2>
            {messages.length === 0 ? (
              <div className="rounded-lg border border-dashed border-border px-4 py-8 text-center text-sm text-muted-foreground">
                No messages recorded for this ticket.
              </div>
            ) : (
              messages.map((message) => (
                <MessageItem key={message.id} message={message} />
              ))
            )}
          </section>

          <DraftEditor ticket={ticket} />
        </div>

        {/* ------------------------- side panel ------------------------- */}
        <aside className="space-y-4">
          <Card className="shadow-none">
            <CardHeader className="pb-2">
              <CardTitle className="flex items-center gap-2 text-sm">
                <ShieldAlert
                  className="size-3.5 text-muted-foreground"
                  aria-hidden="true"
                />
                AI summary
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              {ticket.summary ? (
                <p className="text-sm leading-relaxed text-foreground">
                  {ticket.summary}
                </p>
              ) : (
                <p className="text-sm text-muted-foreground">
                  No summary generated yet.
                </p>
              )}
              <Separator />
              <dl className="space-y-1.5 text-xs">
                <div className="flex justify-between gap-3">
                  <dt className="text-muted-foreground">Category</dt>
                  <dd className="text-right font-medium">{ticket.category}</dd>
                </div>
                <div className="flex justify-between gap-3">
                  <dt className="text-muted-foreground">Priority</dt>
                  <dd className="text-right font-medium">{ticket.priority}</dd>
                </div>
                <div className="flex justify-between gap-3">
                  <dt className="text-muted-foreground">Version</dt>
                  <dd className="text-right font-mono">{ticket.version}</dd>
                </div>
                {ticket.resolution_type ? (
                  <div className="flex justify-between gap-3">
                    <dt className="text-muted-foreground">Resolution</dt>
                    <dd className="text-right font-medium">
                      {ticket.resolution_type}-resolved
                    </dd>
                  </div>
                ) : null}
              </dl>
            </CardContent>
          </Card>

          {ticket.state === "Escalated" ||
          ticket.escalation ||
          ticket.escalation_reason ? (
            <Card className="border-tf-warning/30 shadow-none">
              <CardHeader className="pb-2">
                <CardTitle className="flex items-center gap-2 text-sm">
                  <CircleAlert
                    className="size-3.5 text-tf-warning"
                    aria-hidden="true"
                  />
                  Escalation
                </CardTitle>
              </CardHeader>
              <CardContent className="space-y-2">
                {ticket.escalation ? (
                  <>
                    <Badge variant="outline">
                      {ESCALATION_REASON_LABELS[
                        ticket.escalation.reason_code
                      ] ?? ticket.escalation.reason_code.replace(/_/g, " ")}
                    </Badge>
                    <p className="text-sm leading-relaxed text-foreground">
                      {ticket.escalation.reason_detail}
                    </p>
                    <p className="text-xs text-muted-foreground">
                      Priority {ticket.escalation.priority} ·{" "}
                      {ticket.escalation.assigned_admin_id
                        ? "Assigned"
                        : "Unassigned"}{" "}
                      · <TimeAgo iso={ticket.escalation.created_at} />
                    </p>
                  </>
                ) : ticket.escalation_reason ? (
                  <p className="text-sm leading-relaxed">
                    {ticket.escalation_reason}
                  </p>
                ) : (
                  <p className="text-sm text-muted-foreground">
                    No escalation reason recorded.
                  </p>
                )}
              </CardContent>
            </Card>
          ) : null}

          <Card className="shadow-none">
            <CardHeader className="pb-2">
              <CardTitle className="text-sm">Evidence</CardTitle>
            </CardHeader>
            <CardContent>
              <EvidenceSection evidence={evidence} />
            </CardContent>
          </Card>

          <Card className="shadow-none">
            <CardHeader className="pb-2">
              <CardTitle className="flex items-center gap-2 text-sm">
                <History
                  className="size-3.5 text-muted-foreground"
                  aria-hidden="true"
                />
                Processing history
              </CardTitle>
            </CardHeader>
            <CardContent>
              {ticket.processing_history.length === 0 ? (
                <p className="text-sm text-muted-foreground">
                  No processing runs recorded.
                </p>
              ) : (
                <ol className="space-y-3">
                  {ticket.processing_history.map((entry, i) => (
                    <li
                      key={`${entry.id}-${i}`}
                      className="relative border-l border-border pl-3"
                    >
                      <p className="text-xs font-medium">
                        {entry.stage.replace(/_/g, " ")}
                      </p>
                      <p className="text-xs text-muted-foreground">
                        {entry.run_status}
                        {entry.failure_code ? ` · ${entry.failure_code}` : ""}
                      </p>
                      <p className="text-[11px] text-muted-foreground">
                        {formatDateTime(entry.started_at)}
                      </p>
                    </li>
                  ))}
                </ol>
              )}
            </CardContent>
          </Card>

          <Card className="shadow-none">
            <CardHeader className="pb-2">
              <CardTitle className="text-sm">Audit</CardTitle>
            </CardHeader>
            <CardContent>
              {ticket.audit_events.length === 0 ? (
                <p className="text-sm text-muted-foreground">
                  No audit events recorded.
                </p>
              ) : (
                <ul className="space-y-2">
                  {ticket.audit_events.slice(0, 12).map((event) => (
                    <li key={event.id} className="text-xs">
                      <p className="font-medium">
                        {event.event_type.replace(/_/g, " ")}
                      </p>
                      <p className="text-muted-foreground">
                        {event.actor_type} · <TimeAgo iso={event.created_at} />
                      </p>
                    </li>
                  ))}
                </ul>
              )}
            </CardContent>
          </Card>
        </aside>
      </div>
    </div>
  );
}
