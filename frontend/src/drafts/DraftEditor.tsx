import { zodResolver } from "@hookform/resolvers/zod";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import {
  CheckCircle2,
  CircleAlert,
  Loader2,
  PenLine,
  Send,
  Sparkles,
  Trash2,
  RefreshCw,
} from "lucide-react";
import { useRef, useState } from "react";
import { useForm, useWatch } from "react-hook-form";
import { toast } from "sonner";

import {
  isApiError,
  queryKeys,
  taskflowApi,
  type ResponseDraft,
  type TicketDetail,
} from "@/api";
import { ConfirmDialog } from "@/components/shared/ConfirmDialog";
import { ConflictState } from "@/components/shared/States";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import { Separator } from "@/components/ui/separator";
import { Textarea } from "@/components/ui/textarea";

import { replySchema, type ReplyFormValues } from "./replySchema";

function invalidateTicket(
  queryClient: ReturnType<typeof useQueryClient>,
  ticketId: string,
): void {
  void queryClient.invalidateQueries({
    queryKey: queryKeys.tickets.detail(ticketId),
  });
  void queryClient.invalidateQueries({ queryKey: queryKeys.tickets.lists() });
  void queryClient.invalidateQueries({ queryKey: queryKeys.escalations.all });
  void queryClient.invalidateQueries({ queryKey: queryKeys.dashboard.all });
  void queryClient.invalidateQueries({
    queryKey: queryKeys.drafts.forTicket(ticketId),
  });
}

export function DraftEditor({ ticket }: { ticket: TicketDetail }) {
  const queryClient = useQueryClient();
  const [draftId, setDraftId] = useState<string | null>(null);
  const [draftVersion, setDraftVersion] = useState<number | null>(null);
  const [draftEvidenceCount, setDraftEvidenceCount] = useState(0);
  const [draftWarnings, setDraftWarnings] = useState<string[]>([]);
  const [draftOrigin, setDraftOrigin] = useState<"AI" | "Human" | null>(null);
  const [mode, setMode] = useState<"ai" | "manual">("ai");
  const [confirmSend, setConfirmSend] = useState(false);
  const [confirmResolve, setConfirmResolve] = useState(false);
  const [confirmRegenerate, setConfirmRegenerate] = useState(false);
  const [conflict, setConflict] = useState<string | null>(null);
  const sendKeyRef = useRef<string | null>(null);

  const {
    register,
    handleSubmit,
    setValue,
    getValues,
    reset,
    control,
    formState,
  } = useForm<ReplyFormValues>({
    resolver: zodResolver(replySchema),
    defaultValues: { body_text: "" },
    mode: "onBlur",
  });

  const bodyText = useWatch({ control, name: "body_text" }) ?? "";
  const trimmed = bodyText.trim();
  const isDirty = formState.isDirty;
  const canSend = trimmed.length > 0 && !formState.errors.body_text;
  const isHumanControlled = ticket.ownership_status === "Human";
  const canDraft = ticket.state === "Escalated" || isHumanControlled;
  const isResolved = ticket.state === "Resolved";

  function applyDraft(draft: ResponseDraft) {
    setDraftId(draft.id);
    setDraftVersion(draft.version);
    setDraftEvidenceCount(
      draft.evidence.length || draft.source_reference_ids.length,
    );
    setDraftWarnings(draft.warnings);
    setDraftOrigin(draft.created_by_type);
    setValue("body_text", draft.body_text, {
      shouldDirty: false,
      shouldValidate: true,
    });
    reset({ body_text: draft.body_text });
    sendKeyRef.current = null;
  }

  function handleFormError(error: unknown, fallback: string) {
    if (isApiError(error) && error.isConflict) {
      setConflict(
        error.message ||
          "This ticket changed while you were working. Refresh to see the latest version.",
      );
      return;
    }
    if (isApiError(error) && error.isUnauthorized) {
      toast.error(error.message);
      return;
    }
    toast.error(error instanceof Error ? error.message : fallback);
  }

  const generateMutation = useMutation({
    mutationFn: () => taskflowApi.generateDraft(ticket.id),
    onSuccess: (draft) => {
      applyDraft(draft);
      setConflict(null);
      toast.success("AI draft generated — review before sending.");
    },
    onError: (error) => handleFormError(error, "Could not generate a draft."),
  });

  const regenerateMutation = useMutation({
    mutationFn: () => taskflowApi.regenerateDraft(draftId ?? ""),
    onSuccess: (draft) => {
      applyDraft(draft);
      setConflict(null);
      toast.success("Draft regenerated — review before sending.");
    },
    onError: (error) =>
      handleFormError(error, "Could not regenerate the draft."),
  });

  const sendMutation = useMutation({
    mutationFn: async (values: ReplyFormValues) => {
      const key = sendKeyRef.current ?? crypto.randomUUID();
      sendKeyRef.current = key;
      return taskflowApi.sendReply(ticket.id, {
        final_body: values.body_text.trim(),
        draft_id: draftId ?? undefined,
        idempotency_key: key,
        expected_version: ticket.version,
      });
    },
    onSuccess: (result) => {
      sendKeyRef.current = null;
      setConflict(null);
      if (result.status === "sent") {
        toast.success("Reply sent.");
      } else if (result.status === "pending") {
        toast.info("Reply accepted — delivery is pending confirmation.");
      } else if (result.status === "suppressed") {
        toast.warning(result.detail ?? "Reply was suppressed.");
      } else {
        toast.error(result.detail ?? "Reply could not be delivered.");
      }
      reset({ body_text: "" });
      setDraftId(null);
      setDraftVersion(null);
      setDraftOrigin(null);
      setDraftEvidenceCount(0);
      setDraftWarnings([]);
      invalidateTicket(queryClient, ticket.id);
    },
    onError: (error) => handleFormError(error, "Could not send the reply."),
    onSettled: () => setConfirmSend(false),
  });

  const resolveMutation = useMutation({
    mutationFn: () =>
      taskflowApi.resolveTicket(ticket.id, {
        expected_version: ticket.version,
      }),
    onSuccess: () => {
      setConflict(null);
      toast.success("Ticket resolved.");
      invalidateTicket(queryClient, ticket.id);
    },
    onError: (error) => handleFormError(error, "Could not resolve the ticket."),
    onSettled: () => setConfirmResolve(false),
  });

  const discardMutation = useMutation({
    mutationFn: async () => {
      if (draftId) await taskflowApi.discardDraft(draftId);
    },
    onSuccess: () => {
      reset({ body_text: "" });
      setDraftId(null);
      setDraftVersion(null);
      setDraftOrigin(null);
      setDraftEvidenceCount(0);
      setDraftWarnings([]);
      toast.info("Draft discarded.");
    },
    onError: (error) => handleFormError(error, "Could not discard the draft."),
  });

  function requestRegenerate() {
    if (!draftId) return;
    if (isDirty) setConfirmRegenerate(true);
    else regenerateMutation.mutate();
  }

  function onRequestSend() {
    void handleSubmit(() => setConfirmSend(true))();
  }

  async function refreshTicket() {
    setConflict(null);
    invalidateTicket(queryClient, ticket.id);
  }

  const busy =
    generateMutation.isPending ||
    regenerateMutation.isPending ||
    sendMutation.isPending ||
    resolveMutation.isPending ||
    discardMutation.isPending;

  const bodyTooLong = bodyText.length > 20_000;

  return (
    <section
      aria-label="Response editor"
      className="rounded-lg border border-border bg-card"
    >
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border px-4 py-3">
        <div className="flex items-center gap-2">
          <h2 className="text-sm font-semibold">Response</h2>
          {draftOrigin === "AI" ? (
            <Badge
              variant="outline"
              className="border-tf-brand/30 bg-tf-brand-subtle text-tf-brand"
            >
              <Sparkles className="size-3" aria-hidden="true" />
              AI draft
            </Badge>
          ) : mode === "manual" || draftOrigin === "Human" ? (
            <Badge variant="outline">Manual</Badge>
          ) : null}
          {draftVersion ? (
            <span className="text-xs text-muted-foreground">
              v{draftVersion}
            </span>
          ) : null}
        </div>
        <div className="flex items-center gap-1.5">
          {!isResolved ? (
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={() => setConfirmResolve(true)}
              disabled={busy}
            >
              <CheckCircle2 className="size-3.5" aria-hidden="true" />
              Resolve
            </Button>
          ) : null}
        </div>
      </div>

      {conflict ? (
        <div className="p-4">
          <ConflictState
            message={conflict}
            onRefresh={() => void refreshTicket()}
          />
        </div>
      ) : null}

      <form onSubmit={(e) => e.preventDefault()} className="space-y-3 p-4">
        <div className="flex flex-wrap items-center gap-2">
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={() => generateMutation.mutate()}
            disabled={busy || !canDraft}
            title={
              canDraft
                ? "Generate an AI-assisted draft"
                : "Available for escalated or human-controlled tickets"
            }
          >
            {generateMutation.isPending ? (
              <Loader2 className="size-3.5 animate-spin" aria-hidden="true" />
            ) : (
              <Sparkles className="size-3.5" aria-hidden="true" />
            )}
            {generateMutation.isPending ? "Generating…" : "Generate AI draft"}
          </Button>
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={requestRegenerate}
            disabled={busy || !draftId}
          >
            {regenerateMutation.isPending ? (
              <Loader2 className="size-3.5 animate-spin" aria-hidden="true" />
            ) : (
              <RefreshCw className="size-3.5" aria-hidden="true" />
            )}
            Regenerate
          </Button>
          <Button
            type="button"
            variant="ghost"
            size="sm"
            onClick={() => {
              reset({ body_text: getValues("body_text") });
              setMode((m) => (m === "ai" ? "manual" : "ai"));
              if (!draftId && mode === "ai") setDraftOrigin("Human");
            }}
            disabled={busy}
          >
            <PenLine className="size-3.5" aria-hidden="true" />
            {mode === "ai" ? "Compose manually" : "Back"}
          </Button>
          <Separator orientation="vertical" className="h-5" />
          {trimmed || draftId ? (
            <Button
              type="button"
              variant="ghost"
              size="sm"
              className="text-muted-foreground"
              onClick={() => discardMutation.mutate()}
              disabled={busy}
            >
              <Trash2 className="size-3.5" aria-hidden="true" />
              Discard
            </Button>
          ) : null}
          {!canDraft && !isResolved ? (
            <p className="text-xs text-muted-foreground">
              Take control to work on this ticket, or use this on escalated
              tickets.
            </p>
          ) : null}
        </div>

        <div className="space-y-1.5">
          <Label htmlFor="reply-body" className="sr-only">
            Response body
          </Label>
          <Textarea
            id="reply-body"
            rows={8}
            placeholder={
              mode === "manual"
                ? "Write a reply…"
                : "Generate an AI draft, or write your own reply…"
            }
            aria-invalid={Boolean(formState.errors.body_text) || bodyTooLong}
            aria-describedby="reply-body-help reply-body-error"
            disabled={busy || isResolved}
            className="min-h-[180px] resize-y text-sm leading-relaxed"
            {...register("body_text")}
          />
          <div className="flex items-center justify-between gap-3">
            <p id="reply-body-help" className="text-xs text-muted-foreground">
              {draftEvidenceCount > 0
                ? `${draftEvidenceCount} evidence reference${draftEvidenceCount === 1 ? "" : "s"} attached`
                : "Review content before sending. Nothing is sent automatically."}
            </p>
            <p className="text-xs tabular-nums text-muted-foreground">
              {bodyText.length.toLocaleString()} / 20,000
            </p>
          </div>
          {formState.errors.body_text || bodyTooLong ? (
            <p
              id="reply-body-error"
              className="text-xs text-destructive"
              role="alert"
            >
              {formState.errors.body_text?.message ?? "Response is too long"}
            </p>
          ) : null}
        </div>

        {draftWarnings.length > 0 ? (
          <div className="rounded-md border border-tf-warning/30 bg-tf-warning-subtle px-3 py-2">
            <div className="flex items-start gap-2">
              <CircleAlert
                className="mt-0.5 size-3.5 shrink-0 text-tf-warning"
                aria-hidden="true"
              />
              <ul className="space-y-0.5 text-xs">
                {draftWarnings.map((warning, i) => (
                  <li key={i}>{warning}</li>
                ))}
              </ul>
            </div>
          </div>
        ) : null}

        <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
          <p className="text-xs text-muted-foreground">
            {isHumanControlled
              ? "You have human control. AI drafts are never sent without your explicit action."
              : "AI cannot send replies on human-controlled tickets without release; sends here are explicit operator actions."}
          </p>
          <Button
            type="button"
            size="sm"
            onClick={onRequestSend}
            disabled={!canSend || busy || isResolved || bodyTooLong}
          >
            {sendMutation.isPending ? (
              <Loader2 className="size-3.5 animate-spin" aria-hidden="true" />
            ) : (
              <Send className="size-3.5" aria-hidden="true" />
            )}
            {sendMutation.isPending ? "Sending…" : "Send response"}
          </Button>
        </div>
      </form>

      {/* Confirmation: externally visible customer email */}
      <ConfirmDialog
        open={confirmSend}
        onOpenChange={setConfirmSend}
        title="Send this response to the customer?"
        description={
          <span className="block space-y-2">
            <span className="block">
              This sends an external email to{" "}
              <span className="font-medium">{ticket.customer_email}</span>. Sent
              mail cannot be unsent.
            </span>
            <span className="block rounded-md border border-border bg-muted p-2 text-xs">
              {trimmed.length > 280 ? `${trimmed.slice(0, 280)}…` : trimmed}
            </span>
          </span>
        }
        confirmLabel="Send response"
        disabled={sendMutation.isPending}
        onConfirm={() =>
          sendMutation.mutate({ body_text: getValues("body_text") })
        }
      />

      <ConfirmDialog
        open={confirmResolve}
        onOpenChange={setConfirmResolve}
        title="Resolve this ticket?"
        description="Mark the ticket resolved after reviewing the conversation. Resolution is recorded as human-resolved; it does not send a reply."
        confirmLabel="Resolve ticket"
        disabled={resolveMutation.isPending}
        onConfirm={() => resolveMutation.mutate()}
      />

      <ConfirmDialog
        open={confirmRegenerate}
        onOpenChange={setConfirmRegenerate}
        title="Replace your edits?"
        description="Regenerating will replace your current edits with a new AI draft."
        confirmLabel="Regenerate"
        disabled={regenerateMutation.isPending}
        onConfirm={() => {
          setConfirmRegenerate(false);
          regenerateMutation.mutate();
        }}
      />
    </section>
  );
}
