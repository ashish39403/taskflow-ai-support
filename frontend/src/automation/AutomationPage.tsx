import { zodResolver } from "@hookform/resolvers/zod";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  CheckCircle2,
  CircleAlert,
  Loader2,
  PauseCircle,
  PlayCircle,
  ShieldCheck,
} from "lucide-react";
import { useState } from "react";
import { useForm, useWatch } from "react-hook-form";
import { toast } from "sonner";

import {
  apiErrorMessage,
  isApiError,
  queryKeys,
  taskflowApi,
  type AutomationMode,
} from "@/api";
import { PageHeader } from "@/components/shared/PageHeader";
import { ConfirmDialog } from "@/components/shared/ConfirmDialog";
import { ConflictState, ErrorState } from "@/components/shared/States";
import { formatDateTime, TimeAgo } from "@/components/shared/TimeAgo";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Checkbox } from "@/components/ui/checkbox";
import { Label } from "@/components/ui/label";
import { Separator } from "@/components/ui/separator";
import { Skeleton } from "@/components/ui/skeleton";
import { Textarea } from "@/components/ui/textarea";
import { cn } from "@/lib/utils";

import {
  automationSchema,
  type AutomationFormValues,
} from "./automationSchema";

const MODE_META: Record<
  AutomationMode,
  {
    title: string;
    summary: string;
    impact: string[];
    icon: typeof PlayCircle;
    tone: string;
  }
> = {
  Live: {
    title: "Live Mode",
    summary:
      "Eligible responses may be sent automatically after all safety and quality gates pass.",
    impact: [
      "Automated customer email may go out for eligible tickets.",
      "All policy gates, evidence checks, duplicate checks, and human-takeover checks still apply.",
      "Human control on a ticket suppresses automated sending; global Pause overrides everything.",
      "Mode changes are audited.",
    ],
    icon: PlayCircle,
    tone: "border-tf-danger/30 bg-tf-danger-subtle",
  },
  "Dry Run": {
    title: "Dry Run Mode",
    summary:
      "Messages are processed; responses are generated and recorded; nothing is sent.",
    impact: [
      "No automated customer email is sent.",
      "Full classification, retrieval, generation, and validation still run.",
      "Results are stored as dry-run for operator review.",
      "Manual operator sends remain explicit and separate.",
    ],
    icon: CheckCircle2,
    tone: "border-tf-warning/30 bg-tf-warning-subtle",
  },
  Pause: {
    title: "Pause Mode",
    summary:
      "Automatic processing and sending are stopped; pending work stays visible.",
    impact: [
      "No new automatic processing or delivery.",
      "Recorded work remains visible and safe for operator handling.",
      "No queued job is deleted; mode is rechecked before delivery.",
      "Manual operator actions are not blocked by frontend state; backend authorization applies.",
    ],
    icon: PauseCircle,
    tone: "border-border bg-muted",
  },
};

export function AutomationPage() {
  const queryClient = useQueryClient();
  const [confirmLive, setConfirmLive] = useState(false);
  const [liveAck, setLiveAck] = useState(false);
  const [conflict, setConflict] = useState<string | null>(null);
  const [pendingMode, setPendingMode] = useState<AutomationMode | null>(null);

  const query = useQuery({
    queryKey: queryKeys.automation.settings(),
    queryFn: () => taskflowApi.getAutomationSettings(),
  });

  const form = useForm<AutomationFormValues>({
    resolver: zodResolver(automationSchema),
    defaultValues: { mode: "Pause", reason: "" },
  });
  const reason = useWatch({ control: form.control, name: "reason" }) ?? "";

  const currentMode = query.data?.mode ?? null;

  const mutation = useMutation({
    mutationFn: (values: { mode: AutomationMode; reason?: string }) =>
      taskflowApi.updateAutomationSettings(values),
    onSuccess: (settings) => {
      void queryClient.invalidateQueries({
        queryKey: queryKeys.automation.all,
      });
      void queryClient.invalidateQueries({ queryKey: queryKeys.dashboard.all });
      setConflict(null);
      setConfirmLive(false);
      setPendingMode(null);
      toast.success(`Automation mode set to ${settings.mode}.`);
    },
    onError: (error) => {
      if (isApiError(error) && error.isConflict) {
        setConflict(
          error.message || "Automation settings changed. Refresh and retry.",
        );
        return;
      }
      toast.error(
        apiErrorMessage(error) || "Could not change automation mode.",
      );
    },
    onSettled: () => setPendingMode(null),
  });

  function applyMode(mode: AutomationMode) {
    setPendingMode(mode);
    mutation.mutate({ mode, reason: reason.trim() || undefined });
  }

  function requestMode(mode: AutomationMode) {
    if (mode === currentMode) return;
    if (mode === "Live" && currentMode !== "Live") {
      setLiveAck(false);
      setConfirmLive(true);
      return;
    }
    applyMode(mode);
  }

  const selectedMeta = currentMode ? MODE_META[currentMode] : null;
  const SelectedIcon = selectedMeta?.icon ?? PauseCircle;

  if (query.isLoading) {
    return (
      <div className="space-y-4">
        <PageHeader title="Automation Settings" />
        <Skeleton className="h-32 w-full" />
        <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
          <Skeleton className="h-40" />
          <Skeleton className="h-40" />
          <Skeleton className="h-40" />
        </div>
      </div>
    );
  }

  if (query.isError && !query.data) {
    return (
      <div className="space-y-4">
        <PageHeader title="Automation Settings" />
        <ErrorState
          title="Couldn’t load automation settings"
          message={apiErrorMessage(query.error)}
          onRetry={() => void query.refetch()}
        />
      </div>
    );
  }

  const settings = query.data;

  return (
    <div className="space-y-4">
      <PageHeader
        title="Automation Settings"
        description="Global Live / Dry Run / Pause control for the support automation pipeline."
      />

      {conflict ? (
        <ConflictState
          message={conflict}
          onRefresh={() => {
            setConflict(null);
            void query.refetch();
          }}
        />
      ) : null}

      {/* --------------------- current status --------------------- */}
      <Card className={cn("shadow-none", selectedMeta?.tone)}>
        <CardContent className="flex flex-col gap-4 p-4 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex items-start gap-3">
            <div className="rounded-md bg-background/70 p-2" aria-hidden="true">
              <SelectedIcon className="size-5" />
            </div>
            <div className="space-y-1">
              <div className="flex items-center gap-2">
                <h2 className="text-base font-semibold">
                  {selectedMeta?.title ?? "Unknown mode"}
                </h2>
                {currentMode === "Live" ? (
                  <Badge
                    variant="outline"
                    className="border-tf-danger/30 text-tf-danger"
                  >
                    Live automated email delivery
                  </Badge>
                ) : null}
              </div>
              <p className="max-w-2xl text-sm text-muted-foreground">
                {selectedMeta?.summary}
              </p>
              {settings?.change_reason ? (
                <p className="text-xs text-muted-foreground">
                  Last change reason: {settings.change_reason}
                </p>
              ) : null}
            </div>
          </div>
          <dl className="space-y-1 text-xs text-muted-foreground sm:text-right">
            <div>
              Version{" "}
              <span className="font-mono text-foreground">
                {settings?.version ?? "—"}
              </span>
            </div>
            <div>
              Updated <TimeAgo iso={settings?.updated_at} />
            </div>
            <div
              title={
                settings?.updated_at
                  ? formatDateTime(settings.updated_at)
                  : undefined
              }
            >
              {settings?.updated_at ? formatDateTime(settings.updated_at) : "—"}
            </div>
            <div>Changed by {settings?.changed_by_admin_id ?? "—"}</div>
          </dl>
        </CardContent>
      </Card>

      {currentMode === "Pause" ? (
        <div className="flex items-start gap-2 rounded-md border border-border bg-muted px-3 py-2 text-xs text-muted-foreground">
          <CircleAlert
            className="mt-0.5 size-3.5 shrink-0"
            aria-hidden="true"
          />
          <span>
            Paused. No automated customer email. Global pause overrides any
            ticket-level permission to send.
          </span>
        </div>
      ) : currentMode === "Dry Run" ? (
        <div className="flex items-start gap-2 rounded-md border border-border bg-muted px-3 py-2 text-xs text-muted-foreground">
          <ShieldCheck
            className="mt-0.5 size-3.5 shrink-0"
            aria-hidden="true"
          />
          <span>
            Dry Run. Responses are generated and recorded but no automated
            customer email is sent.
          </span>
        </div>
      ) : currentMode === "Live" ? (
        <div className="flex items-start gap-2 rounded-md border border-tf-danger/30 bg-tf-danger-subtle px-3 py-2 text-xs">
          <CircleAlert
            className="mt-0.5 size-3.5 shrink-0 text-tf-danger"
            aria-hidden="true"
          />
          <span>
            Live. Eligible automated customer emails may send after every
            policy, evidence, duplicate, freshness, ownership, and mode check
            passes.
          </span>
        </div>
      ) : null}

      {/* ------------------------- mode picker ------------------------- */}
      <div
        className="grid grid-cols-1 gap-3 md:grid-cols-3"
        role="group"
        aria-label="Automation mode"
      >
        {(Object.keys(MODE_META) as AutomationMode[]).map((mode) => {
          const meta = MODE_META[mode];
          const Icon = meta.icon;
          const isCurrent = currentMode === mode;
          const isPending = pendingMode === mode && mutation.isPending;
          return (
            <button
              key={mode}
              type="button"
              onClick={() => requestMode(mode)}
              disabled={mutation.isPending || isCurrent}
              aria-pressed={isCurrent}
              className={cn(
                "rounded-lg border bg-card p-4 text-left transition-colors",
                "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
                "disabled:cursor-default",
                isCurrent
                  ? "border-primary ring-1 ring-primary/30"
                  : "border-border hover:bg-muted",
                !isCurrent && !mutation.isPending ? "cursor-pointer" : "",
              )}
            >
              <div className="mb-2 flex items-center justify-between">
                <span className="flex items-center gap-2 text-sm font-semibold">
                  <Icon
                    className="size-4 text-muted-foreground"
                    aria-hidden="true"
                  />
                  {meta.title}
                </span>
                {isCurrent ? (
                  <Badge variant="secondary" className="text-[11px]">
                    Current
                  </Badge>
                ) : isPending ? (
                  <Loader2
                    className="size-4 animate-spin text-muted-foreground"
                    aria-hidden="true"
                  />
                ) : null}
              </div>
              <p className="mb-3 text-xs leading-relaxed text-muted-foreground">
                {meta.summary}
              </p>
              <ul className="space-y-1.5">
                {meta.impact.map((item) => (
                  <li
                    key={item}
                    className="flex items-start gap-1.5 text-xs text-muted-foreground"
                  >
                    <span
                      className="mt-1 size-1 shrink-0 rounded-full bg-muted-foreground/50"
                      aria-hidden="true"
                    />
                    {item}
                  </li>
                ))}
              </ul>
              {mode === "Live" && !isCurrent ? (
                <p className="mt-3 flex items-center gap-1.5 text-xs font-medium text-tf-danger">
                  <CircleAlert className="size-3" aria-hidden="true" />
                  Requires explicit confirmation
                </p>
              ) : null}
            </button>
          );
        })}
      </div>

      <Separator />

      {/* ------------------------- change reason ------------------------- */}
      <Card className="shadow-none">
        <CardHeader className="pb-2">
          <CardTitle className="text-sm">Change details</CardTitle>
        </CardHeader>
        <CardContent className="space-y-1.5">
          <Label htmlFor="automation-reason">
            Reason for change (recorded in audit)
          </Label>
          <Textarea
            id="automation-reason"
            rows={3}
            maxLength={500}
            placeholder="e.g. Enabling live automation after dry-run review…"
            {...form.register("reason")}
          />
          {form.formState.errors.reason ? (
            <p className="text-xs text-destructive" role="alert">
              {form.formState.errors.reason.message}
            </p>
          ) : null}
          <p className="text-xs text-muted-foreground">
            A reason is recommended; it is stored with the mode change in audit
            records.
          </p>
        </CardContent>
      </Card>

      {/* ------------- confirmation: enable Live automated email ------------- */}
      <ConfirmDialog
        open={confirmLive}
        onOpenChange={setConfirmLive}
        title="Enable Live automated email delivery?"
        description={
          <span className="block space-y-2">
            <span className="block">
              In Live Mode, Taskflow may send automated customer emails for
              eligible tickets{" "}
              <strong>without per-message operator confirmation</strong> once
              every safety, policy, evidence, duplicate, freshness, ownership,
              and mode check passes.
            </span>
            <span className="block">
              Human control on a ticket suppresses automated sending; Pause
              overrides all automated delivery. This change is audited.
            </span>
          </span>
        }
        confirmLabel="Enable Live Mode"
        destructive
        disabled={!liveAck || mutation.isPending}
        onConfirm={() => applyMode("Live")}
      >
        <div className="flex items-start gap-2 py-1">
          <Checkbox
            id="live-ack"
            checked={liveAck}
            onCheckedChange={(checked) => setLiveAck(checked === true)}
          />
          <Label
            htmlFor="live-ack"
            className="text-xs leading-relaxed font-normal"
          >
            I understand eligible responses may be sent automatically to
            customers in Live Mode, and that this changes externally visible
            behavior.
          </Label>
        </div>
      </ConfirmDialog>
    </div>
  );
}
