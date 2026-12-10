import { useQuery } from "@tanstack/react-query";
import {
  Bot,
  CircleAlert,
  Clock,
  ShieldAlert,
  Inbox,
  MessageSquareCheck,
  ShieldCheck,
  UserCheck,
  type LucideIcon,
} from "lucide-react";
import { Link } from "react-router-dom";

import { apiErrorMessage, queryKeys, taskflowApi } from "@/api";
import type { AutomationMode } from "@/api/contracts";
import { PageHeader } from "@/components/shared/PageHeader";
import { KpiCard } from "@/components/shared/KpiCard";
import {
  CardSkeleton,
  EmptyState,
  ErrorState,
  StaleDataNotice,
} from "@/components/shared/States";
import { formatDateTime, TimeAgo } from "@/components/shared/TimeAgo";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";

import { lazy, Suspense } from "react";

const TicketTrendChart = lazy(() =>
  import("./ActivityChart").then((m) => ({ default: m.TicketTrendChart })),
);
const CategoryBreakdownChart = lazy(() =>
  import("./ActivityChart").then((m) => ({
    default: m.CategoryBreakdownChart,
  })),
);

const MODE_DESCRIPTIONS: Record<AutomationMode, string> = {
  Live: "Eligible responses may send automatically after all gates pass.",
  "Dry Run":
    "Responses are generated and recorded; no automated customer email is sent.",
  Pause:
    "Automatic processing and sending are paused; pending work stays visible.",
};

function formatRate(value: number | null): string {
  if (value === null || Number.isNaN(value)) return "—";
  return `${(value * 100).toFixed(1)}%`;
}

function StatIcon({ icon: Icon }: { icon: LucideIcon }) {
  return <Icon className="size-4" aria-hidden="true" />;
}

export function DashboardPage() {
  const metricsQuery = useQuery({
    queryKey: queryKeys.dashboard.metrics({}),
    queryFn: () => taskflowApi.getDashboardMetrics(),
    placeholderData: (previous) => previous,
  });

  const activityQuery = useQuery({
    queryKey: queryKeys.dashboard.activity({}),
    queryFn: () => taskflowApi.getDashboardActivity(),
    placeholderData: (previous) => previous,
  });

  const automationQuery = useQuery({
    queryKey: queryKeys.automation.settings(),
    queryFn: () => taskflowApi.getAutomationSettings(),
  });

  const metrics = metricsQuery.data;
  const activity = activityQuery.data;
  const mode: AutomationMode =
    automationQuery.data?.mode ?? metrics?.current_mode ?? "Pause";

  return (
    <div className="space-y-4">
      <PageHeader
        title="Dashboard"
        description="Support volume, resolution, escalation, and automation health."
        actions={
          <Button asChild variant="outline" size="sm">
            <Link to="/automation">Automation settings</Link>
          </Button>
        }
      />

      {metricsQuery.isError && metrics ? (
        <StaleDataNotice onRetry={() => void metricsQuery.refetch()} />
      ) : null}

      {metricsQuery.isError && !metrics ? (
        <ErrorState
          title="Couldn’t load metrics"
          message={apiErrorMessage(metricsQuery.error)}
          onRetry={() => void metricsQuery.refetch()}
        />
      ) : !metrics ? (
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
          <CardSkeleton className="rounded-lg border border-border bg-card p-4" />
          <CardSkeleton className="rounded-lg border border-border bg-card p-4" />
          <CardSkeleton className="rounded-lg border border-border bg-card p-4" />
          <CardSkeleton className="rounded-lg border border-border bg-card p-4" />
        </div>
      ) : (
        <>
          {/* ------------------------------ KPIs ------------------------------ */}
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
            <KpiCard
              label="Total support tickets"
              value={metrics.total_tickets}
              hint={`Window ${formatDateTime(metrics.window.from)} → ${formatDateTime(metrics.window.to)}`}
              icon={<StatIcon icon={Inbox} />}
            />
            <KpiCard
              label="AI-resolved tickets"
              value={metrics.ai_resolved_tickets}
              hint="Resolution type AI, per resolution criteria"
              icon={<StatIcon icon={Bot} />}
            />
            <KpiCard
              label="Human-resolved tickets"
              value={metrics.human_resolved_tickets}
              hint="Explicitly confirmed by an operator"
              icon={<StatIcon icon={UserCheck} />}
            />
            <KpiCard
              label="Pending escalations"
              value={metrics.pending_escalations}
              hint="Escalated and awaiting human review"
              icon={<StatIcon icon={CircleAlert} />}
            />
            <KpiCard
              label="Autonomous resolution rate"
              value={formatRate(metrics.autonomous_resolution_rate)}
              hint={
                metrics.autonomous_resolution_rate_denominator === 0
                  ? "No eligible conversations in window"
                  : `${metrics.autonomous_resolution_rate_numerator} / ${metrics.autonomous_resolution_rate_denominator} eligible · target 70%`
              }
              icon={<StatIcon icon={ShieldCheck} />}
            />
            <KpiCard
              label="Processing failures"
              value={metrics.processing_failures}
              hint="Retryable + failed; failed work is never shown as resolved"
              icon={<StatIcon icon={CircleAlert} />}
              valueClassName={
                metrics.processing_failures > 0 ? "text-tf-danger" : undefined
              }
            />
            <KpiCard
              label="Recent delivery outcomes"
              value={metrics.recent_delivery_outcomes.sent}
              hint={`sent · ${metrics.recent_delivery_outcomes.failed} failed · ${metrics.recent_delivery_outcomes.pending} pending · ${metrics.recent_delivery_outcomes.dry_run} dry run · ${metrics.recent_delivery_outcomes.suppressed} suppressed · ${metrics.recent_delivery_outcomes.ambiguous} ambiguous`}
              icon={<StatIcon icon={MessageSquareCheck} />}
            />
            <KpiCard
              label="Automation mode"
              value={mode}
              hint={MODE_DESCRIPTIONS[mode]}
              icon={<StatIcon icon={Clock} />}
            />
          </div>

          <p className="text-xs text-muted-foreground">
            Measurement status:{" "}
            <span className="font-medium">{metrics.measurement_status}</span>
            {metrics.measurement_status === "target"
              ? " (not yet measured)"
              : ""}{" "}
            · freshness{" "}
            <span className="font-medium">
              <TimeAgo iso={metrics.generated_at} />
            </span>
            {" · "}generated {formatDateTime(metrics.generated_at)} ·
            denominators and windows are reported per metric; no target is shown
            as a measured result.
          </p>
        </>
      )}

      {/* --------------------------- charts --------------------------- */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <Card className="shadow-none lg:col-span-2">
          <CardHeader className="pb-2">
            <CardTitle className="text-sm">Ticket trends</CardTitle>
          </CardHeader>
          <CardContent>
            {activityQuery.isError && !activity ? (
              <ErrorState
                message={apiErrorMessage(activityQuery.error)}
                onRetry={() => void activityQuery.refetch()}
              />
            ) : !activity ? (
              <CardSkeleton className="h-56" />
            ) : (
              <Suspense fallback={<CardSkeleton className="h-56" />}>
                <TicketTrendChart data={activity.trend} />
              </Suspense>
            )}
          </CardContent>
        </Card>

        <Card className="shadow-none">
          <CardHeader className="pb-2">
            <CardTitle className="text-sm">By category</CardTitle>
          </CardHeader>
          <CardContent>
            {activityQuery.isError && !activity ? (
              <ErrorState
                message={apiErrorMessage(activityQuery.error)}
                onRetry={() => void activityQuery.refetch()}
              />
            ) : !activity ? (
              <CardSkeleton className="h-56" />
            ) : (
              <Suspense fallback={<CardSkeleton className="h-56" />}>
                <CategoryBreakdownChart data={activity.by_category} />
              </Suspense>
            )}
          </CardContent>
        </Card>
      </div>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        {/* ------------------------- activity ------------------------- */}
        <Card className="shadow-none">
          <CardHeader className="pb-2">
            <CardTitle className="text-sm">Recent activity</CardTitle>
          </CardHeader>
          <CardContent>
            {activityQuery.isError && !activity ? (
              <ErrorState
                message={apiErrorMessage(activityQuery.error)}
                onRetry={() => void activityQuery.refetch()}
              />
            ) : !activity ? (
              <CardSkeleton />
            ) : activity.recent_activity.length === 0 ? (
              <EmptyState
                title="No recent activity"
                description="Events will appear as tickets are processed."
              />
            ) : (
              <ul className="space-y-3">
                {activity.recent_activity.slice(0, 8).map((event) => (
                  <li key={event.id} className="flex items-start gap-2.5">
                    <span
                      className="mt-1.5 size-1.5 shrink-0 rounded-full bg-muted-foreground/50"
                      aria-hidden="true"
                    />
                    <div className="min-w-0 flex-1">
                      <p className="truncate text-sm">
                        {event.event_type.replace(/_/g, " ")}
                      </p>
                      <p className="text-xs text-muted-foreground">
                        {event.actor_type} · <TimeAgo iso={event.created_at} />
                      </p>
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </CardContent>
        </Card>

        {/* --------------------- escalated preview --------------------- */}
        <Card className="shadow-none">
          <CardHeader className="pb-2">
            <div className="flex items-center justify-between">
              <CardTitle className="text-sm">Pending escalations</CardTitle>
              <Button asChild variant="ghost" size="xs">
                <Link to="/escalations">
                  View queue
                  <ShieldAlert className="size-3" aria-hidden="true" />
                </Link>
              </Button>
            </div>
          </CardHeader>
          <CardContent>
            <EscalatedPreview />
          </CardContent>
        </Card>
      </div>
    </div>
  );
}

function EscalatedPreview() {
  const query = useQuery({
    queryKey: queryKeys.escalations.list({
      status: "pending",
      priority: "",
      page: 1,
      page_size: 5,
    }),
    queryFn: () =>
      taskflowApi.listEscalations({
        status: "pending",
        priority: "",
        page: 1,
        page_size: 5,
      }),
  });

  if (query.isError && !query.data) {
    return (
      <ErrorState
        message={apiErrorMessage(query.error)}
        onRetry={() => void query.refetch()}
      />
    );
  }
  if (!query.data) return <CardSkeleton />;
  if (query.data.items.length === 0) {
    return (
      <EmptyState
        title="No pending escalations"
        description="Escalated tickets will appear here."
      />
    );
  }

  return (
    <ul className="space-y-3">
      {query.data.items.slice(0, 5).map((item) => (
        <li key={item.id}>
          <Link
            to={`/tickets/${item.ticket_id}`}
            className="flex items-start gap-2.5 rounded-md p-1.5 -mx-1.5 transition-colors hover:bg-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          >
            <span
              className={
                item.priority === "Urgent" || item.priority === "High"
                  ? "mt-1.5 size-1.5 shrink-0 rounded-full bg-tf-danger"
                  : "mt-1.5 size-1.5 shrink-0 rounded-full bg-tf-warning"
              }
              aria-hidden="true"
            />
            <div className="min-w-0 flex-1">
              <p className="truncate text-sm font-medium">{item.subject}</p>
              <p className="truncate text-xs text-muted-foreground">
                {item.reason_detail}
              </p>
            </div>
            <Badge variant="outline" className="shrink-0 text-[11px]">
              {item.priority}
            </Badge>
          </Link>
        </li>
      ))}
    </ul>
  );
}
