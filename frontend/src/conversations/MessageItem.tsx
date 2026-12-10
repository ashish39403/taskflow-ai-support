import { Bot, CircleAlert, Paperclip, User } from "lucide-react";

import type { ConversationMessage } from "@/api/contracts";
import { DeliveryBadge } from "@/components/shared/StatusBadge";
import { formatDateTime } from "@/components/shared/TimeAgo";
import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";

export function MessageItem({ message }: { message: ConversationMessage }) {
  const isOutbound = message.direction === "outbound";
  const timestamp = message.provider_received_at ?? message.created_at;

  return (
    <article
      className={cn(
        "rounded-lg border border-border p-4",
        isOutbound ? "bg-muted/40" : "bg-card",
      )}
      aria-label={`${isOutbound ? "Outgoing" : "Incoming"} message from ${message.sender_address}`}
    >
      <header className="mb-2 flex flex-wrap items-center justify-between gap-2">
        <div className="flex min-w-0 items-center gap-2">
          <span
            className={cn(
              "flex size-6 shrink-0 items-center justify-center rounded-full",
              isOutbound
                ? "bg-tf-brand-subtle text-tf-brand"
                : "bg-muted text-muted-foreground",
            )}
            aria-hidden="true"
          >
            {isOutbound ? (
              <Bot className="size-3.5" />
            ) : (
              <User className="size-3.5" />
            )}
          </span>
          <div className="min-w-0">
            <p className="truncate text-sm font-medium">
              {message.sender_address || "(unknown sender)"}
              {message.recipient_addresses.length > 0 ? (
                <span className="font-normal text-muted-foreground">
                  {" "}
                  → {message.recipient_addresses.join(", ")}
                </span>
              ) : null}
            </p>
            {message.subject ? (
              <p className="truncate text-xs text-muted-foreground">
                {message.subject}
              </p>
            ) : null}
          </div>
        </div>
        <div className="flex shrink-0 items-center gap-2">
          <Badge
            variant="outline"
            className={cn(
              "text-[11px]",
              isOutbound
                ? "border-tf-brand/30 text-tf-brand"
                : "text-muted-foreground",
            )}
          >
            {isOutbound ? "Outgoing" : "Incoming"}
          </Badge>
          <time
            dateTime={timestamp}
            className="whitespace-nowrap text-xs text-muted-foreground"
          >
            {formatDateTime(timestamp)}
          </time>
        </div>
      </header>

      {/* Customer content rendered as plain text — never raw HTML. */}
      <div className="whitespace-pre-wrap break-words text-sm leading-relaxed text-foreground">
        {message.body_text || (
          <span className="italic text-muted-foreground">(empty body)</span>
        )}
      </div>

      {message.has_attachments ? (
        <p className="mt-3 flex items-center gap-1.5 rounded-md border border-tf-warning/30 bg-tf-warning-subtle px-2.5 py-1.5 text-xs">
          <Paperclip className="size-3.5" aria-hidden="true" />
          Attachment present — attachment-dependent requests require human
          review; attachments are not processed.
        </p>
      ) : null}

      {isOutbound && message.delivery ? (
        <footer className="mt-3 flex flex-wrap items-center gap-x-3 gap-y-1.5 border-t border-border pt-2.5 text-xs text-muted-foreground">
          <DeliveryBadge status={message.delivery.status} />
          <span>
            Mode:{" "}
            <span className="text-foreground">{message.delivery.mode}</span>
          </span>
          <span>
            Sent by:{" "}
            <span className="text-foreground">
              {message.delivery.sent_by_type}
            </span>
          </span>
          <span className="truncate">
            From:{" "}
            <span className="text-foreground">
              {message.delivery.sender_address}
            </span>
          </span>
          {message.delivery.failure_code ? (
            <span className="flex items-center gap-1 text-tf-danger">
              <CircleAlert className="size-3" aria-hidden="true" />
              {message.delivery.failure_code}
            </span>
          ) : null}
          {message.delivery.attempted_at ? (
            <span>
              Attempted {formatDateTime(message.delivery.attempted_at)}
            </span>
          ) : null}
        </footer>
      ) : null}
    </article>
  );
}
