import {
  Ban,
  CheckCircle2,
  Circle,
  CircleDot,
  Clock,
  Inbox,
  OctagonX,
  RefreshCw,
  User,
  type LucideIcon,
} from "lucide-react";

import type { OwnershipStatus, TicketPriority } from "@/api/contracts";
import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";

/* ------------------------- ticket state ------------------------- */

const STATE_STYLES: Record<string, { className: string; icon: LucideIcon }> = {
  New: { className: "border-border bg-muted text-foreground", icon: Circle },
  "AI Processing": {
    className: "border-tf-info/30 bg-tf-info-subtle text-tf-info",
    icon: RefreshCw,
  },
  "Awaiting Customer": {
    className: "border-tf-info/30 bg-tf-info-subtle text-tf-info",
    icon: Clock,
  },
  Escalated: {
    className: "border-tf-warning/40 bg-tf-warning-subtle text-foreground",
    icon: CircleDot,
  },
  "Human Handling": {
    className: "border-tf-brand/30 bg-tf-brand-subtle text-tf-brand",
    icon: User,
  },
  Resolved: {
    className: "border-tf-success/30 bg-tf-success-subtle text-tf-success",
    icon: CheckCircle2,
  },
};

export function StatusBadge({
  state,
  className,
}: {
  state: string;
  className?: string;
}) {
  const style = STATE_STYLES[state] ?? {
    className: "border-border bg-muted text-muted-foreground",
    icon: Circle,
  };
  const Icon = style.icon;
  return (
    <Badge variant="outline" className={cn(style.className, className)}>
      <Icon className="size-3" aria-hidden="true" />
      {state}
    </Badge>
  );
}

/* --------------------------- priority --------------------------- */

const PRIORITY_STYLES: Record<TicketPriority, string> = {
  Urgent: "border-tf-danger/40 bg-tf-danger-subtle text-tf-danger",
  High: "border-tf-danger/30 bg-tf-danger-subtle text-foreground",
  Medium: "border-tf-warning/40 bg-tf-warning-subtle text-foreground",
  Low: "border-border bg-muted text-muted-foreground",
};

export function PriorityBadge({
  priority,
  className,
}: {
  priority: TicketPriority;
  className?: string;
}) {
  return (
    <Badge
      variant="outline"
      className={cn(
        PRIORITY_STYLES[priority] ?? PRIORITY_STYLES.Low,
        className,
      )}
    >
      {/* Text + styling; priority is never communicated by color alone. */}
      {priority}
    </Badge>
  );
}

/* --------------------------- resolution --------------------------- */

export function ResolutionBadge({
  resolutionType,
  className,
}: {
  resolutionType: "AI" | "Human" | null;
  className?: string;
}) {
  if (resolutionType === "AI") {
    return (
      <Badge
        variant="outline"
        className={cn(
          "border-tf-brand/30 bg-tf-brand-subtle text-tf-brand",
          className,
        )}
      >
        <CheckCircle2 className="size-3" aria-hidden="true" />
        AI-resolved
      </Badge>
    );
  }
  if (resolutionType === "Human") {
    return (
      <Badge
        variant="outline"
        className={cn(
          "border-tf-success/30 bg-tf-success-subtle text-tf-success",
          className,
        )}
      >
        <User className="size-3" aria-hidden="true" />
        Human-resolved
      </Badge>
    );
  }
  return (
    <Badge
      variant="outline"
      className={cn("border-border text-muted-foreground", className)}
    >
      Unresolved
    </Badge>
  );
}

/* --------------------------- handled by --------------------------- */

export function OwnershipBadge({
  ownership,
  className,
}: {
  ownership: OwnershipStatus;
  className?: string;
}) {
  const isHuman = ownership === "Human";
  return (
    <Badge
      variant="outline"
      className={cn(
        isHuman
          ? "border-tf-brand/30 bg-tf-brand-subtle text-tf-brand"
          : "border-border bg-muted text-muted-foreground",
        className,
      )}
    >
      {isHuman ? (
        <User className="size-3" aria-hidden="true" />
      ) : (
        <Inbox className="size-3" aria-hidden="true" />
      )}
      {isHuman ? "Human-handled" : "AI-handled"}
    </Badge>
  );
}

/* ----------------------- processing status ----------------------- */

export function ProcessingBadge({
  status,
  className,
}: {
  status: string;
  className?: string;
}) {
  if (status === "failed") {
    return (
      <Badge
        variant="outline"
        className={cn(
          "border-tf-danger/40 bg-tf-danger-subtle text-tf-danger",
          className,
        )}
      >
        <OctagonX className="size-3" aria-hidden="true" />
        Processing failed
      </Badge>
    );
  }
  if (status === "retryable_failed") {
    return (
      <Badge
        variant="outline"
        className={cn(
          "border-tf-warning/40 bg-tf-warning-subtle text-foreground",
          className,
        )}
      >
        <RefreshCw className="size-3" aria-hidden="true" />
        Retryable failure
      </Badge>
    );
  }
  if (status === "processing") {
    return (
      <Badge
        variant="outline"
        className={cn(
          "border-tf-info/30 bg-tf-info-subtle text-tf-info",
          className,
        )}
      >
        <RefreshCw className="size-3 animate-spin" aria-hidden="true" />
        Processing
      </Badge>
    );
  }
  return null;
}

/* ---------------------------- category ---------------------------- */

export function CategoryBadge({
  category,
  className,
}: {
  category: string;
  className?: string;
}) {
  return (
    <Badge
      variant="outline"
      className={cn("border-border text-muted-foreground", className)}
    >
      {category}
    </Badge>
  );
}

export function DeliveryBadge({
  status,
  className,
}: {
  status: string;
  className?: string;
}) {
  const styles: Record<string, string> = {
    sent: "border-tf-success/30 bg-tf-success-subtle text-tf-success",
    failed: "border-tf-danger/40 bg-tf-danger-subtle text-tf-danger",
    pending: "border-tf-info/30 bg-tf-info-subtle text-tf-info",
    dry_run: "border-tf-warning/40 bg-tf-warning-subtle text-foreground",
    suppressed: "border-border bg-muted text-muted-foreground",
    ambiguous: "border-tf-warning/40 bg-tf-warning-subtle text-tf-warning",
  };
  const icons: Record<string, LucideIcon> = {
    sent: CheckCircle2,
    failed: OctagonX,
    pending: Clock,
    dry_run: Ban,
    suppressed: Ban,
    ambiguous: CircleDot,
  };
  const Icon = icons[status] ?? Circle;
  const label = status.replace(/_/g, " ");
  return (
    <Badge
      variant="outline"
      className={cn(styles[status] ?? "border-border", className)}
    >
      <Icon className="size-3" aria-hidden="true" />
      {label}
    </Badge>
  );
}
